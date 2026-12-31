"""Shared JSON helpers: dotted-path diffs and LLM-output extraction."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple


_JSON_FENCE = re.compile(r"```(?:json)?\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)
_JSON_OBJECT = re.compile(r"(\{.*\})", re.DOTALL)


def flatten_dict(data: Dict[str, Any], parent_key: str = "") -> Dict[str, Any]:
    items: Dict[str, Any] = {}
    for key, value in data.items():
        dotted = f"{parent_key}.{key}" if parent_key else str(key)
        if isinstance(value, dict):
            items.update(flatten_dict(value, dotted))
        else:
            items[dotted] = value
    return items


def get_by_path(data: Dict[str, Any], path: str) -> Any:
    cursor: Any = data
    for part in path.split("."):
        if not isinstance(cursor, dict) or part not in cursor:
            return None
        cursor = cursor[part]
    return cursor


def compute_diff(old_state: Dict[str, Any], new_state: Dict[str, Any]) -> Dict[str, Any]:
    flat_old = flatten_dict(old_state)
    flat_new = flatten_dict(new_state)
    diff: Dict[str, Any] = {"changed": {}, "added": {}, "removed": {}}
    for key, value in flat_new.items():
        if key not in flat_old:
            diff["added"][key] = value
        elif flat_old[key] != value:
            diff["changed"][key] = {"from": flat_old[key], "to": value}
    for key, value in flat_old.items():
        if key not in flat_new:
            diff["removed"][key] = value
    return diff


def first_immutable_violation(
    diff: Dict[str, Any], immutable_paths: List[str]
) -> Optional[str]:
    for path in immutable_paths:
        if path in diff["changed"] or path in diff["removed"]:
            return path
    return None


def rejection_hint(
    path: str,
    old_state: Dict[str, Any],
    immutable_paths: List[str],
) -> str:
    expected = get_by_path(old_state, path)
    return (
        f"Path '{path}' is immutable and must remain {json.dumps(expected)}. "
        f"Do not change or remove any of: {immutable_paths}. "
        "Resubmit the complete state frame with those paths restored.\n"
        f"CURRENT_VALID_STATE:\n{json.dumps(old_state, indent=2)}"
    )


def parse_llm_json(raw_input: str) -> Dict[str, Any]:
    """Extract a JSON object from markdown fences or surrounding prose."""
    if not isinstance(raw_input, str) or not raw_input.strip():
        raise ValueError("Empty tool payload.")

    text = raw_input.strip()
    fence = _JSON_FENCE.search(text)
    if fence:
        text = fence.group(1).strip()
    else:
        match = _JSON_OBJECT.search(text)
        if match:
            text = match.group(1)

    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        raise ValueError("Tool payload must be a JSON object.")
    return parsed


def dump_compact(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def split_diff(diff: Dict[str, Any]) -> Tuple[int, int, int]:
    return (
        len(diff.get("changed", {})),
        len(diff.get("added", {})),
        len(diff.get("removed", {})),
    )
