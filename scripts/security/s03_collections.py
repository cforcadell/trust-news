"""Resolve S03 order data collections from the effective News Handler configuration."""

import re


def collection_names(handler_data: dict) -> dict[str, str]:
    result = {}
    for key, setting, fallback in (("orders", "MONGO_COLLECTION", "orders"),
                                   ("events", "MONGO_EVENTS_COLLECTION", "events"),
                                   ("validations", "MONGO_VALIDATIONS_COLLECTION", "validations")):
        name = handler_data.get(setting, fallback)
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,62}", name):
            raise RuntimeError(f"Invalid collection name for {key}")
        result[key] = name
    if len(set(result.values())) != len(result):
        raise RuntimeError("S03 order data collections must be distinct")
    return result
