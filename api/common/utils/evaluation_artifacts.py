"""Private, immutable artifacts on an explicitly provisioned persistent volume.

All writers/readers must mount the same root. References contain no filesystem
paths. Quotas are enforced under a process-independent lock, before publication.
"""
import fcntl
import hashlib
import json
import os
import re
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ARTIFACT_BYTES = 8 * 1024 * 1024
VALIDATION_BYTES = 32 * 1024 * 1024
ORDER_BYTES = 128 * 1024 * 1024
RETENTION_DAYS = 30


def canonical_bytes(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False, default=str).encode("utf-8")


def artifact_root():
    raw = os.getenv("EVALUATION_ARTIFACT_ROOT")
    if not raw:
        raise ValueError("EVALUATION_ARTIFACT_STORAGE_UNAVAILABLE")
    root = Path(raw)
    if not root.is_absolute() or not root.is_dir() or not os.access(root, os.W_OK | os.R_OK):
        raise ValueError("EVALUATION_ARTIFACT_STORAGE_UNAVAILABLE")
    return root


def _scope(value):
    return hashlib.sha256(str(value).encode()).hexdigest()


def save_artifact(value, *, order_id, validation_id, stage):
    data = canonical_bytes(value)
    if len(data) > ARTIFACT_BYTES:
        raise ValueError("ARTIFACT_BYTE_BUDGET")
    root = artifact_root()
    directory = root / _scope(order_id)
    directory.mkdir(mode=0o700, exist_ok=True)
    digest = hashlib.sha256(data).hexdigest()
    identity = _scope(f"{validation_id}:{stage}:{digest}")
    path = directory / (identity + ".json")
    with (directory / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        index_path = directory / "index.json"
        index = json.loads(index_path.read_text()) if index_path.exists() else {}
        if identity not in index:
            if sum(item["size_bytes"] for item in index.values()) + len(data) > ORDER_BYTES:
                raise ValueError("ORDER_ARTIFACT_BYTE_BUDGET")
            if sum(item["size_bytes"] for item in index.values()
                   if item["validation_id"] == validation_id) + len(data) > VALIDATION_BYTES:
                raise ValueError("VALIDATION_ARTIFACT_BYTE_BUDGET")
            now = datetime.now(timezone.utc)
            index[identity] = {"schema_version": "evaluation-artifact-v1", "artifact_id": identity,
                               "sha256": digest, "size_bytes": len(data), "stage": stage,
                               "validation_id": validation_id, "created_at": now.isoformat(),
                               "expires_at": (now + timedelta(days=RETENTION_DAYS)).isoformat()}
            _atomic_write(path, data)
            _atomic_write(index_path, canonical_bytes(index))
        return dict(index[identity])


def _atomic_write(path, data):
    fd, temporary = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def load_artifact(reference, *, order_id):
    identity = reference.get("artifact_id", "")
    if not re.fullmatch(r"[a-f0-9]{64}", identity):
        raise ValueError("INVALID_ARTIFACT_REFERENCE")
    directory = artifact_root() / _scope(order_id)
    index = json.loads((directory / "index.json").read_text())
    stored = index.get(identity)
    if not stored or stored["sha256"] != reference.get("sha256"):
        raise ValueError("ARTIFACT_REFERENCE_MISMATCH")
    if datetime.fromisoformat(stored["expires_at"]) <= datetime.now(timezone.utc):
        raise ValueError("ARTIFACT_EXPIRED")
    data = (directory / (identity + ".json")).read_bytes()
    if len(data) != stored["size_bytes"] or hashlib.sha256(data).hexdigest() != stored["sha256"]:
        raise ValueError("ARTIFACT_INTEGRITY_ERROR")
    return json.loads(data)
