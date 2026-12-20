"""Bounded publication and durable replay of exactly the serialized result.

The runtime root must be a persistent, service-private volume. The outbox holds
only projected messages and is intentionally independent of evaluation capture.
"""
import asyncio
import hashlib
import json
import logging
import os
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

from aiokafka import AIOKafkaProducer as KafkaProducer

from common.utils.evaluation_artifacts import canonical_bytes
from common.utils.evaluation_projection import project_message

logger = logging.getLogger(__name__)
INFRA_BYTES = 4 * 1024 * 1024
APPLICATION_BYTES = 3584 * 1024
RETRY_BASE_SECONDS = 2
RETRY_MAX_SECONDS = 30


@dataclass(frozen=True)
class QueuedDelivery:
    event_id: str
    queued: bool = True


def consumer_size_kwargs():
    limit = int(os.getenv("KAFKA_MAX_MESSAGE_BYTES", str(INFRA_BYTES)))
    return {"max_partition_fetch_bytes": limit, "fetch_max_bytes": limit * 4}


def terminal_message(message, size):
    """A delivery failure is a real ERROR, never an UNKNOWN/false vote."""
    payload = message.get("payload") or {}
    action = message.get("action")
    common = {key: payload[key] for key in (
        "order_id", "validation_mode", "assertion_index", "idAssertion", "validator_id",
        "idValidator", "postId", "categoryId", "correlation_id", "timestamp") if key in payload}
    error = {"stage": "TRANSPORT", "code": "KAFKA_MESSAGE_TOO_LARGE",
             "message": "Functional message exceeds the configured transport budget",
             "retryable": False}
    if action in {"light_validation_completed", "validation_completed", "light_validation_request", "request_validation"}:
        light = action.startswith("light_")
        common.update(execution_status="ERROR", error=error["message"], error_details=error,
                      **({"verdict": None, "description": error["message"]} if light else
                         {"approval": None, "text": error["message"]}))
        action = "light_validation_completed" if light else "validation_completed"
    elif action in {"generate_assertions", "assertions_generated", "assertions_not_generated"}:
        action = "assertions_not_generated"
        common = {"text": "", "publisher": "transport", "error": error["message"], "attempts": 0}
    elif action in {"upload_ipfs", "ipfs_uploaded", "register_blockchain", "blockchain_registered"}:
        action = "blockchain_registration_failed"
        common = error
    else:
        raise ValueError("KAFKA_MESSAGE_TOO_LARGE")
    common["evaluation_capture"] = {"schema_version": "evaluation-capture-v1", "capture_status": "NOT_CAPTURED",
                                     "reason": "DELIVERY_FAILED", "original_bytes": size}
    return {"action": action, "order_id": message.get("order_id", ""),
            "evaluation": message.get("evaluation", {}), "payload": common}


def prepare_message(value, *, limit=None):
    limit = limit or min(APPLICATION_BYTES, int(os.getenv("KAFKA_MAX_MESSAGE_BYTES", str(INFRA_BYTES))) - 65536)
    if limit < 16384:
        raise ValueError("Kafka application budget must reserve at least 16 KiB for errors")
    message = json.loads(value) if isinstance(value, (bytes, str)) else value
    projected = project_message(message)
    data = canonical_bytes(projected)
    original_size = len(data)
    terminal = original_size > limit
    if terminal:
        projected = terminal_message(projected, original_size)
        data = canonical_bytes(projected)
        if len(data) > min(limit, 16384):
            raise ValueError("Terminal transport message exceeds budget")
    return data, terminal, original_size


class DeliveryJournal:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("BEGIN IMMEDIATE")
        self.db.execute("CREATE TABLE IF NOT EXISTS outbox (id TEXT PRIMARY KEY, topic TEXT, value BLOB, key BLOB, sent INTEGER DEFAULT 0)")
        self.db.execute("CREATE TABLE IF NOT EXISTS results (id TEXT PRIMARY KEY, value BLOB)")
        self.db.execute("CREATE TABLE IF NOT EXISTS inbox (id TEXT PRIMARY KEY, value BLOB, done INTEGER DEFAULT 0)")
        # Existing PVCs contain the original inbox schema. Preserve pending work
        # and completed offsets when introducing the retry budget.
        columns = {row[1] for row in self.db.execute("PRAGMA table_info(inbox)")}
        for column, definition in (
            ("failures", "INTEGER NOT NULL DEFAULT 0"),
            ("last_error_type", "TEXT"),
            ("terminal_error", "TEXT"),
            ("failed_at", "TEXT"),
        ):
            if column not in columns:
                self.db.execute(f"ALTER TABLE inbox ADD COLUMN {column} {definition}")
        self.db.commit()

    def put(self, topic, value, key=None):
        identity = hashlib.sha256(topic.encode() + b"\0" + (key or b"") + b"\0" + value).hexdigest()
        self.db.execute("INSERT OR IGNORE INTO outbox(id,topic,value,key) VALUES (?,?,?,?)", (identity, topic, value, key))
        self.db.commit()
        return identity

    def pending(self):
        return self.db.execute("SELECT id,topic,value,key FROM outbox WHERE sent=0 LIMIT 100").fetchall()

    def acknowledge(self, identity):
        self.db.execute("UPDATE outbox SET sent=1 WHERE id=?", (identity,))
        self.db.commit()

    def result(self, identity):
        row = self.db.execute("SELECT value FROM results WHERE id=?", (identity,)).fetchone()
        return json.loads(row[0]) if row else None

    def save_result(self, identity, value):
        self.db.execute("INSERT OR IGNORE INTO results VALUES (?,?)", (identity, canonical_bytes(value)))
        self.db.commit()

    def inbox_failure(self, identity, failures, error_type, terminal_error=None):
        self.db.execute(
            "UPDATE inbox SET failures=?, last_error_type=?, terminal_error=?, "
            "failed_at=CURRENT_TIMESTAMP, done=? WHERE id=?",
            (failures, error_type, terminal_error, int(terminal_error is not None), identity),
        )
        self.db.commit()


def retryable_handler_error(error):
    """Explicit permanent errors fail immediately; unknown errors have a finite budget."""
    if isinstance(error, (ValueError, TypeError, KeyError, AttributeError)):
        return False
    if getattr(error, "retriable", None) is False or getattr(error, "retryable", None) is False:
        return False
    status = getattr(error, "status_code", None)
    if isinstance(status, int) and 400 <= status < 500:
        return status in {408, 429}
    return True


def runtime_journal(name="execution"):
    root = Path(os.getenv("KAFKA_OUTBOX_ROOT", "/var/lib/trustnews/runtime"))
    return DeliveryJournal(root / (name + ".sqlite3"))


async def consume_durable(consumer, handler, *, concurrency=1, name="requests"):
    """Commit transport offsets only after a durable inbox write.

    Retried callbacks must use a stable result identity before external effects.
    Work still pending at shutdown is replayed with its persisted failure count.
    A terminal failure retains the original inbox entry for investigation.
    """
    from aiokafka.structs import TopicPartition
    max_retries = int(os.getenv("KAFKA_MAX_RETRIES", "3"))
    if max_retries < 0:
        raise ValueError("KAFKA_MAX_RETRIES must be non-negative")
    journal = runtime_journal(name)
    tasks = set()
    active = set()
    slots = asyncio.Semaphore(concurrency)

    async def execute(identity, value):
        try:
            async with slots:
                failures, last_error = journal.db.execute(
                    "SELECT failures,last_error_type FROM inbox WHERE id=?", (identity,)
                ).fetchone()
                if failures > max_retries:
                    # The configured budget may have been lowered since shutdown.
                    journal.inbox_failure(identity, failures, last_error, "KAFKA_RETRIES_EXHAUSTED")
                    logger.error("durable_work terminal=KAFKA_RETRIES_EXHAUSTED journal=%s event=%s failures=%s",
                                 name, identity, failures)
                    return
                while failures <= max_retries:
                    try:
                        await handler(value)
                    except asyncio.CancelledError:
                        raise
                    except Exception as error:
                        failures += 1
                        error_type = type(error).__name__
                        terminal = None
                        if not retryable_handler_error(error):
                            terminal = "KAFKA_PERMANENT_HANDLER_ERROR"
                        elif failures > max_retries:
                            terminal = "KAFKA_RETRIES_EXHAUSTED"
                        journal.inbox_failure(identity, failures, error_type, terminal)
                        if terminal:
                            logger.error("durable_work terminal=%s journal=%s event=%s failures=%s error_type=%s",
                                         terminal, name, identity, failures, error_type)
                            return
                        delay = min(RETRY_MAX_SECONDS, RETRY_BASE_SECONDS * 2 ** min(failures - 1, 4))
                        logger.warning("durable_work retry_pending=true journal=%s event=%s failures=%s max_retries=%s delay=%s error_type=%s",
                                       name, identity, failures, max_retries, delay, error_type)
                        await asyncio.sleep(delay)
                    else:
                        journal.db.execute("UPDATE inbox SET done=1 WHERE id=?", (identity,))
                        journal.db.commit()
                        return
        finally:
            active.discard(identity)

    def schedule(identity, value):
        if identity not in active:
            active.add(identity)
            task = group.create_task(execute(identity, value))
            tasks.add(task)
            task.add_done_callback(tasks.discard)

    try:
        # Storage failures must reach the consumer loop instead of disappearing
        # in a discarded background task. The inbox remains the replay source.
        async with asyncio.TaskGroup() as group:
            for identity, value in journal.db.execute("SELECT id,value FROM inbox WHERE done=0").fetchall():
                schedule(identity, value)
            async for record in consumer:
                while len(tasks) >= concurrency * 2:
                    await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                identity = f"{record.topic}:{record.partition}:{record.offset}"
                journal.db.execute("INSERT OR IGNORE INTO inbox(id,value) VALUES (?,?)", (identity, record.value))
                journal.db.commit()
                await consumer.commit({TopicPartition(record.topic, record.partition): record.offset + 1})
                done, value = journal.db.execute("SELECT done,value FROM inbox WHERE id=?", (identity,)).fetchone()
                if not done:
                    schedule(identity, value)
    finally:
        journal.db.close()


class BoundedKafkaProducer(KafkaProducer):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("max_request_size", int(os.getenv("KAFKA_MAX_MESSAGE_BYTES", str(INFRA_BYTES))))
        kwargs.setdefault("enable_idempotence", True)
        super().__init__(*args, **kwargs)
        self.journal = None
        self.replay_task = None
        self.delivery_lock = asyncio.Lock()

    async def start(self):
        root = Path(os.getenv("KAFKA_OUTBOX_ROOT", "/var/lib/trustnews/runtime"))
        self.journal = DeliveryJournal(root / "delivery.sqlite3")
        await super().start()
        self.replay_task = asyncio.create_task(self._replay())

    async def stop(self):
        if self.replay_task:
            self.replay_task.cancel()
            await asyncio.gather(self.replay_task, return_exceptions=True)
        await super().stop()
        if self.journal:
            self.journal.db.close()

    async def send_and_wait(self, topic, value=None, key=None, **kwargs):
        data, terminal, original_size = prepare_message(value)
        if terminal:
            topic = os.getenv("TOPIC_RESPONSES", "fake_news_responses")
        identity = self.journal.put(topic, data, key)
        started = time.monotonic()
        async with self.delivery_lock:
            try:
                result = await super().send_and_wait(topic, data, key=key, **kwargs)
                self.journal.acknowledge(identity)
                logger.info("kafka_delivery bytes=%s original_bytes=%s terminal=%s seconds=%.6f",
                            len(data), original_size, terminal, time.monotonic() - started)
                return result
            except Exception:
                logger.warning("kafka_delivery pending=true bytes=%s", len(data))
                # Durable acceptance must not make HTTP callers release quotas:
                # replay can still publish this exact message after a timeout.
                return QueuedDelivery(identity)

    async def _replay(self):
        while True:
            await asyncio.sleep(2)
            async with self.delivery_lock:
                for identity, topic, value, key in self.journal.pending():
                    try:
                        await super().send_and_wait(topic, value, key=key)
                        self.journal.acknowledge(identity)
                    except Exception:
                        logger.warning("kafka_delivery replay_pending=true")
                        break
