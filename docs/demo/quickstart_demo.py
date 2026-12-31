#!/usr/bin/env python3
"""No-model quickstart demo for the VHS recording.

Shows: growing transcript dropped from the assembled payload, a fact read from
the SQLite ledger, and per-turn receipts staying flat (message_count == 2).
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

# Allow `python docs/demo/quickstart_demo.py` from a checkout.
_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from zerorot.adapter import ZeroRotAdapter


def main() -> None:
    data_dir = os.environ.get("ZEROROT_DEMO_DIR") or tempfile.mkdtemp(prefix="zerorot_demo_")
    print("# 0(rot) quickstart — local memory sandbox, no model calls")
    print(f"# data_dir={data_dir}")
    print()

    adapter = ZeroRotAdapter(
        initial_state={
            "meta": {"session_id": "demo", "step_counter": 1},
            "prefs": {"theme": "light"},
            "runtime": {},
        },
        immutable_paths=["meta.session_id"],
        session_id="demo",
        data_dir=data_dir,
    )

    history = []
    print("## Run turns through the drop-in adapter")
    for turn in range(1, 5):
        history.append(
            {
                "role": "user",
                "content": f"OLD_TRANSCRIPT_TURN_{turn}: bulky tool dump and chatter",
            }
        )
        history.append(
            {
                "role": "assistant",
                "content": json.dumps(
                    {
                        "meta": {"session_id": "demo", "step_counter": turn + 1},
                        "prefs": {"theme": "dark", "contact": "email"},
                        "runtime": {"last_turn": turn},
                    }
                ),
            }
        )
        payload, receipt = adapter.from_traditional_history(
            system_persona="You are a local 0(rot) worker.",
            chat_history=history,
            new_user_delta=f"CURRENT_REQUEST_{turn}",
            auto_commit=True,
        )
        blob = "\n".join(message["content"] for message in payload)
        dropped = "OLD_TRANSCRIPT_TURN_1" not in blob
        print(
            f"turn={turn} messages={receipt.message_count} "
            f"tokens≈{receipt.token_estimate} "
            f"old_transcript_dropped={dropped} "
            f"ceiling_ok={receipt.ceiling_respected}"
        )

    print()
    print("## Fact from the SQLite ledger (not the transcript)")
    theme = adapter.query_fact("prefs.theme")
    contact = adapter.query_fact("prefs.contact")
    print(f"query_fact('prefs.theme')   -> {theme!r}")
    print(f"query_fact('prefs.contact') -> {contact!r}")

    print()
    print("## Receipts stay flat while a naive history would grow")
    print("message_count is 2 every turn; token estimate tracks scratchpad, not turn count.")
    print("done.")


if __name__ == "__main__":
    main()
