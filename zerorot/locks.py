"""Atomic, cross-platform advisory file lock (O_EXCL create)."""

from __future__ import annotations

import os
import time
from types import TracebackType
from typing import Optional, Type


class FileLock:
    """Exclusive lock file with stale-lock recovery.

    Creation uses O_CREAT|O_EXCL so two processes cannot both believe they
    hold the lock. A leftover lock older than `stale_after` seconds is removed.
    """

    def __init__(
        self,
        path: str,
        timeout: float = 5.0,
        stale_after: float = 30.0,
        poll_interval: float = 0.01,
    ):
        self.path = path
        self.timeout = timeout
        self.stale_after = stale_after
        self.poll_interval = poll_interval
        self._fd: Optional[int] = None

    def acquire(self) -> None:
        directory = os.path.dirname(self.path)
        if directory:
            os.makedirs(directory, exist_ok=True)

        deadline = time.time() + self.timeout
        while True:
            try:
                self._fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(self._fd, str(os.getpid()).encode("ascii"))
                return
            except FileExistsError:
                self._break_if_stale()
                if time.time() >= deadline:
                    raise TimeoutError(f"Timed out waiting for lock: {self.path}")
                time.sleep(self.poll_interval)

    def release(self) -> None:
        if self._fd is not None:
            try:
                os.close(self._fd)
            except OSError:
                pass
            self._fd = None
        try:
            os.remove(self.path)
        except FileNotFoundError:
            pass

    def _break_if_stale(self) -> None:
        try:
            age = time.time() - os.path.getmtime(self.path)
        except FileNotFoundError:
            return
        if age >= self.stale_after:
            try:
                os.remove(self.path)
            except FileNotFoundError:
                return

    def __enter__(self) -> "FileLock":
        self.acquire()
        return self

    def __exit__(
        self,
        exc_type: Optional[Type[BaseException]],
        exc: Optional[BaseException],
        tb: Optional[TracebackType],
    ) -> None:
        self.release()
