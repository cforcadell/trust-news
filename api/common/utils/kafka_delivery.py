"""Bounded Kafka publication and at-least-once processing."""
import asyncio
import json
import logging
import os
import time
from contextvars import ContextVar

from aiokafka import AIOKafkaProducer as KafkaProducer, AIOKafkaConsumer, ConsumerRebalanceListener
from aiokafka.errors import KafkaError

from common.utils.evaluation_artifacts import canonical_bytes
from common.utils.evaluation_projection import project_message

logger = logging.getLogger(__name__)
INFRA_BYTES = 4 * 1024 * 1024
APPLICATION_BYTES = 3584 * 1024
RETRY_BASE_SECONDS = 2
RETRY_MAX_SECONDS = 30
_publication_seconds = ContextVar("kafka_publication_seconds", default=None)


def consumer_size_kwargs():
    limit = int(os.getenv("KAFKA_MAX_MESSAGE_BYTES", str(INFRA_BYTES)))
    return {"max_partition_fetch_bytes": limit, "fetch_max_bytes": limit * 4}


def terminal_message(message, size, *, code="KAFKA_MESSAGE_TOO_LARGE", detail="Functional message exceeds the configured transport budget", status_code=None):
    """A delivery failure is a real ERROR, never an UNKNOWN/false vote."""
    payload = message.get("payload") or {}
    action = message.get("action")
    common = {key: payload[key] for key in (
        "order_id", "validation_mode", "assertion_index", "idAssertion", "validator_id",
        "idValidator", "postId", "categoryId", "correlation_id", "timestamp") if key in payload}
    error = {"stage": "TRANSPORT", "code": code,
             "message": detail,
             "retryable": False}
    if status_code is not None:
        error["status_code"] = status_code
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
    if action == "assertions_not_generated":
        common["error_details"] = error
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


def handler_http_status(error):
    status = getattr(error, "status_code", None)
    if status is None:
        status = getattr(getattr(error, "response", None), "status_code", None)
    return status if isinstance(status, int) else None


def retryable_handler_error(error):
    """Explicit permanent errors fail immediately; unknown errors have a finite budget."""
    if isinstance(error, (ValueError, TypeError, KeyError, AttributeError)):
        return False
    if getattr(error, "retriable", None) is False or getattr(error, "retryable", None) is False:
        return False
    status = handler_http_status(error)
    if status is not None and 400 <= status < 500:
        return status in {408, 429}
    return True


class ProcessingRebalanceListener(ConsumerRebalanceListener):
    def __init__(self):
        self.generation = 0
        self.tasks = set()

    async def on_partitions_revoked(self, revoked):
        self.generation += 1
        for task in self.tasks:
            task.cancel()

    async def on_partitions_assigned(self, assigned):
        self.generation += 1


class ProcessingKafkaConsumer(AIOKafkaConsumer):
    def __init__(self, *topics, **kwargs):
        kwargs["enable_auto_commit"] = False
        # The order budget is 30 minutes. Processing can include long I/O.
        kwargs.setdefault("max_poll_interval_ms", 30 * 60 * 1000)
        super().__init__(**kwargs)
        self.processing_listener = ProcessingRebalanceListener()
        self.subscribe(topics=topics, listener=self.processing_listener)


def has_functional_identity(value):
    try:
        message = json.loads(value)
    except (ValueError, TypeError):
        return False
    if not isinstance(message, dict):
        return False
    payload = message.get("payload")
    return bool(message.get("order_id") or (isinstance(payload, dict) and payload.get("postId")))


async def publish_terminal_error(producer, value, error):
    message = json.loads(value)
    if not message.get("order_id"):
        raise ValueError("Cannot correlate terminal Kafka error")
    code = "KAFKA_RETRIES_EXHAUSTED" if retryable_handler_error(error) else "KAFKA_PERMANENT_HANDLER_ERROR"
    status = handler_http_status(error)
    detail = type(error).__name__ if status is None else f"{type(error).__name__} (HTTP {status})"
    if status in {401, 403}:
        code = "KAFKA_HANDLER_AUTHORIZATION_FAILED"
    terminal = terminal_message(message, len(value), code=code, detail=detail, status_code=status)
    await producer.send_and_wait(os.getenv("TOPIC_RESPONSES", "fake_news_responses"), canonical_bytes(terminal))


async def consume_at_least_once(consumer, handler, *, concurrency=1, name="requests", on_terminal=None):
    """Keep a bounded window of records, committing only successful partition prefixes."""
    max_retries = int(os.getenv("KAFKA_MAX_RETRIES", "3"))
    if max_retries < 0 or concurrency < 1:
        raise ValueError("Invalid Kafka retry or concurrency configuration")
    listener = consumer.processing_listener

    async def execute(record):
        started = time.monotonic()
        timestamp = getattr(record, "timestamp", None)
        queue_seconds = max(0, time.time() - timestamp / 1000) if timestamp is not None else None
        try:
            message = json.loads(record.value)
        except (ValueError, TypeError):
            message = {}
        if not isinstance(message, dict):
            message = {}
        payload = message.get("payload")
        if not isinstance(payload, dict):
            payload = {}
        order_id = str(message.get("order_id") or payload.get("order_id") or "")[:100]
        assertion_id = str(payload.get("idAssertion") or "")[:100]
        validator_id = str(payload.get("validator_id") or payload.get("idValidator") or "")[:100]
        publication = [0.0]
        token = _publication_seconds.set(publication)
        try:
            return await process(record)
        finally:
            elapsed = time.monotonic() - started
            logger.info("kafka_record_timing consumer=%s order_id=%s assertion_id=%s validator_id=%s topic=%s partition=%s offset=%s "
                        "queue_seconds=%s processing_seconds=%.6f publication_seconds=%.6f total_seconds=%.6f",
                        name, order_id, assertion_id, validator_id, getattr(record, "topic", None),
                        getattr(record, "partition", None), record.offset, queue_seconds,
                        max(0, elapsed - publication[0]), publication[0], elapsed)
            _publication_seconds.reset(token)

    async def process(record):
        for attempt in range(max_retries + 1):
            try:
                await handler(record.value)
                return True
            except Exception as error:
                if not retryable_handler_error(error) or attempt == max_retries:
                    logger.error("kafka_processing terminal=true consumer=%s offset=%s error_type=%s",
                                 name, record.offset, type(error).__name__)
                    if isinstance(error, ValueError) and not has_functional_identity(record.value):
                        # A permanently malformed, uncorrelatable record has no order effect to resolve.
                        logger.error("kafka_processing discarded_uncorrelated=true consumer=%s offset=%s", name, record.offset)
                        return True
                    if on_terminal:
                        try:
                            await on_terminal(record.value, error)
                            return True
                        except Exception:
                            logger.exception("Kafka terminal resolution failed")
                    return False
                await asyncio.sleep(min(RETRY_MAX_SECONDS, RETRY_BASE_SECONDS * 2 ** attempt))

    pending = {}
    generation = listener.generation
    exhausted = False

    async def clear_pending():
        for task in listener.tasks:
            task.cancel()
        await asyncio.gather(*listener.tasks, return_exceptions=True)
        listener.tasks.clear()
        pending.clear()

    def failed(task):
        return task.done() and (task.cancelled() or task.exception() is not None or not task.result())

    try:
        while True:
            if generation != listener.generation:
                await clear_pending()
                generation = listener.generation

            # If a record cannot be resolved, drain the current window before
            # rewinding. No later record can commit across that gap.
            retry = any(failed(task) for records in pending.values() for _, task in records)
            if retry:
                await asyncio.gather(*listener.tasks, return_exceptions=True)
                if generation != listener.generation:
                    continue

            offsets = {}
            prefixes = {}
            for partition, records in pending.items():
                for index, (record, task) in enumerate(records):
                    if not task.done() or failed(task):
                        break
                    offsets[partition] = record.offset + 1
                    prefixes[partition] = index + 1

            if offsets:
                try:
                    await consumer.commit(offsets)
                except KafkaError as error:
                    logger.warning("Kafka offset commit failed: %s", type(error).__name__)
                    retry = True
                    await asyncio.gather(*listener.tasks, return_exceptions=True)
                else:
                    if generation != listener.generation:
                        continue
                    for partition, count in prefixes.items():
                        records = pending[partition]
                        for _, task in records[:count]:
                            listener.tasks.discard(task)
                        del records[:count]
                        if not records:
                            del pending[partition]

            if generation != listener.generation:
                continue
            if retry:
                for partition, records in pending.items():
                    if partition in consumer.assignment():
                        consumer.seek(partition, records[0][0].offset)
                await clear_pending()
                await asyncio.sleep(RETRY_MAX_SECONDS)
                continue

            # Finished records behind an unfinished prefix occupy bookkeeping
            # space, but not execution slots. Bound both to limit replay and memory.
            active_count = sum(not task.done() for task in listener.tasks)
            pending_count = sum(len(records) for records in pending.values())
            available = min(concurrency - active_count, 6 * concurrency - pending_count)
            if exhausted and not pending:
                raise StopAsyncIteration
            if available and not exhausted:
                try:
                    batch = await consumer.getmany(timeout_ms=100 if pending else 1000,
                                                   max_records=available)
                except StopAsyncIteration:
                    # Finite consumers used by tests follow the same drain path.
                    exhausted = True
                    continue
                if generation != listener.generation:
                    if batch:
                        # The fetch crossed a rebalance. Reconnect from committed
                        # offsets instead of guessing the new owner's position.
                        raise RuntimeError("Kafka assignment changed during fetch")
                    continue
                for partition, records in batch.items():
                    for record in records:
                        task = asyncio.create_task(execute(record))
                        pending.setdefault(partition, []).append((record, task))
                        listener.tasks.add(task)
                if batch:
                    continue

            if pending:
                active = {task for task in listener.tasks if not task.done()}
                if active and (not available or exhausted):
                    await asyncio.wait(active, return_when=asyncio.FIRST_COMPLETED)
                else:
                    # getmany may return immediately when there are no records.
                    await asyncio.sleep(0)
    finally:
        await clear_pending()


async def supervise_consumer(run):
    """Reconnect a stopped consumer using the broker's committed offsets."""
    delay = RETRY_BASE_SECONDS
    while True:
        started = time.monotonic()
        try:
            await run()
        except Exception:
            logger.exception("Kafka consumer stopped; reconnecting")
        if time.monotonic() - started > RETRY_MAX_SECONDS:
            delay = RETRY_BASE_SECONDS
        await asyncio.sleep(delay)
        delay = min(RETRY_MAX_SECONDS, delay * 2)


class BoundedKafkaProducer(KafkaProducer):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("max_request_size", int(os.getenv("KAFKA_MAX_MESSAGE_BYTES", str(INFRA_BYTES))))
        kwargs.setdefault("enable_idempotence", True)
        self.ack_timeout = kwargs.get("request_timeout_ms", 40000) / 1000
        super().__init__(*args, **kwargs)

    async def send_and_wait(self, topic, value=None, key=None, **kwargs):
        data, terminal, original_size = prepare_message(value)
        if terminal:
            topic = os.getenv("TOPIC_RESPONSES", "fake_news_responses")
        started = time.monotonic()
        try:
            result = await asyncio.wait_for(super().send_and_wait(topic, data, key=key, **kwargs),
                                            timeout=self.ack_timeout)
        finally:
            elapsed = time.monotonic() - started
            publication = _publication_seconds.get()
            if publication is not None:
                publication[0] += elapsed
        logger.info("kafka_delivery bytes=%s original_bytes=%s terminal=%s seconds=%.6f",
                    len(data), original_size, terminal, elapsed)
        return result
