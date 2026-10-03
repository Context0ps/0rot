"""Typed results and errors used by the harness."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Dict, Optional


class ZeroRotError(Exception):
    """Base error for harness failures that are not mutation rejections."""


class SessionNotFoundError(ZeroRotError):
    pass


@dataclass
class MutationResult:
    ok: bool
    status: str
    message: str
    diff: Dict[str, Any] = field(default_factory=lambda: {"changed": {}, "added": {}, "removed": {}})
    version: Optional[int] = None
    hint: Optional[str] = None
    session_id: Optional[str] = None

    def __str__(self) -> str:
        prefix = f"{self.status}: {self.message}"
        if self.status == "SUCCESS":
            return f"{prefix} Delta: {json.dumps(self.diff, ensure_ascii=False)}"
        if self.hint:
            return f"{prefix}\nHINT: {self.hint}"
        return prefix


def success_result(
    message: str,
    diff: Dict[str, Any],
    version: int,
    session_id: str,
) -> MutationResult:
    return MutationResult(
        ok=True,
        status="SUCCESS",
        message=message,
        diff=diff,
        version=version,
        session_id=session_id,
    )


def rejected_result(
    message: str,
    diff: Dict[str, Any],
    hint: str,
    session_id: str,
    version: Optional[int] = None,
) -> MutationResult:
    return MutationResult(
        ok=False,
        status="REJECTED",
        message=message,
        diff=diff,
        version=version,
        hint=hint,
        session_id=session_id,
    )


def error_result(message: str, session_id: Optional[str] = None) -> MutationResult:
    return MutationResult(
        ok=False,
        status="ERROR",
        message=message,
        session_id=session_id,
    )


def ceiling_exceeded_result(
    message: str,
    diff: Dict[str, Any],
    hint: str,
    session_id: str,
    version: Optional[int] = None,
) -> MutationResult:
    return MutationResult(
        ok=False,
        status="CEILING_EXCEEDED",
        message=message,
        diff=diff,
        version=version,
        hint=hint,
        session_id=session_id,
    )
