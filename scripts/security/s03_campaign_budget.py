"""Persistent, fail-closed E2E request budget shared by campaign phases.

Each reservation is durable before the caller sends a request. A reservation is
never refunded after an ambiguous response. The caller owns the campaign lock.
"""

from __future__ import annotations

import json
import os
import secrets
from datetime import datetime, timezone
from pathlib import Path


HARD_LIMIT = 15


def load_budget(path: Path, campaign_id: str, limit: int) -> dict:
    if not 0 <= limit <= HARD_LIMIT:
        raise ValueError(f"E2E limit must be between 0 and {HARD_LIMIT}")
    if not path.exists():
        return {"schema": 1, "campaign_id": campaign_id, "limit": limit, "reservations": []}
    if path.is_symlink() or path.stat().st_mode & 0o077:
        raise ValueError("Budget ledger must be a private regular file")
    value = json.loads(path.read_text(encoding="utf-8"))
    if (value.get("schema") != 1 or value.get("campaign_id") != campaign_id
            or not isinstance(value.get("limit"), int)
            or not isinstance(value.get("reservations"), list)):
        raise ValueError("Budget ledger does not match this campaign")
    if limit > value["limit"]:
        raise ValueError("Resume cannot raise the E2E limit")
    if len(value["reservations"]) > limit:
        raise ValueError("Requested limit is below already reserved requests")
    value["limit"] = limit
    return value


def save_budget(path: Path, value: dict) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.parent.stat().st_mode & 0o077:
        raise ValueError("Budget directory must have mode 0700")
    temporary = path.with_name(f".{path.name}.{secrets.token_hex(8)}.tmp")
    fd = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(value, handle, sort_keys=True, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        parent_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(parent_fd)
        finally:
            os.close(parent_fd)
    finally:
        temporary.unlink(missing_ok=True)


def reserve(path: Path, value: dict, case_id: str) -> dict | None:
    if len(value["reservations"]) >= value["limit"]:
        return None
    item = {"case_id": case_id, "request_id": secrets.token_hex(16),
            "reserved_at": datetime.now(timezone.utc).isoformat(), "result": "unknown"}
    value["reservations"].append(item)
    save_budget(path, value)
    return item
