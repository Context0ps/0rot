"""Deterministic token estimates used to disclose payload-growth claims.

The harness does not call a vendor tokenizer. Estimates use the common
characters/4 heuristic so tests stay offline and reproducible.
"""

from __future__ import annotations

from typing import Dict, Iterable, List, Sequence, Tuple


def estimate_text_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def estimate_messages_tokens(messages: Sequence[Dict[str, str]]) -> int:
    total = 0
    for message in messages:
        total += 4
        total += estimate_text_tokens(message.get("content", ""))
        total += estimate_text_tokens(message.get("role", ""))
    return total


def payload_char_count(messages: Sequence[Dict[str, str]]) -> int:
    return sum(len(message.get("content", "")) for message in messages)


def traditional_history(
    system_persona: str,
    turns: Iterable[Tuple[str, str]],
) -> List[Dict[str, str]]:
    """Append-only chat history: system + every prior user/assistant pair."""
    messages = [{"role": "system", "content": system_persona}]
    for user_text, assistant_text in turns:
        messages.append({"role": "user", "content": user_text})
        messages.append({"role": "assistant", "content": assistant_text})
    return messages


def growth_ratio(values: Sequence[int]) -> float:
    if not values:
        return 0.0
    start = max(values[0], 1)
    return values[-1] / start
