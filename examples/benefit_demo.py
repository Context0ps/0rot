#!/usr/bin/env python3
"""Full benefit demo: flatten the window, then rewind a wrong path.

This script drives the real ZeroRotAdapter / SQLite store. It does not call a
vendor model. Each turn invents a tool dump sized like real nginx, git, SQL,
and stack-trace output so append-only history has something expensive to keep.

What is measured
- Per-turn prompt size (harness vs append-only chat)
- Cumulative billed tokens if each turn pays for the whole context again
- Whether a wrong-path marker survives rollback in either design
- Exact scratchpad fields before and after rollback

Token estimates use characters/4. Re-run to refresh examples/benefit_results.json.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from typing import Any, Dict, List, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from zerorot.adapter import ZeroRotAdapter
from zerorot.templates import ZeroRotTemplateGenerator
from zerorot.tokens import estimate_messages_tokens, traditional_history


PERSONA = (
    "You are a staging deploy engineer. Use tools to mutate the scratchpad. "
    "Do not keep logs in chat. Persist only structured facts."
)
CHECKPOINT_STEP = 10
WRONG_PATH_START = 11
WRONG_PATH_END = 14
WRONG_MARKER = "WRONG_PATH_FORCE_MIGRATION_OK"
RESULTS_NAME = "benefit_results.json"


def _dump_nginx(step: int, marker: str) -> str:
    lines = [
        f'10.0.4.{i % 40} - - [02/Oct/2026:20:{step:02d}:{i:02d}] '
        f'"GET /health?probe={step}-{i} HTTP/1.1" 200 184'
        for i in range(36)
    ]
    return "TOOL nginx_access.log\n" + "\n".join(lines) + f"\nMARKER={marker}\n"


def _dump_stack(step: int, marker: str) -> str:
    frames = [
        f'  File "/var/www/app/deploy/phase_{step}.py", line {40 + i}, in apply_{i}\n'
        f'    cursor.execute(sql_{i} + payload_{step})\n'
        for i in range(18)
    ]
    return (
        "TOOL traceback\nIntegrityError: null value in column \"revision\"\n"
        + "".join(frames)
        + f"MARKER={marker}\n"
    )


def _dump_git(step: int, marker: str) -> str:
    hunks = [
        f"diff --git a/app/settings_{i}.py b/app/settings_{i}.py\n"
        f"@@ -12,6 +12,9 @@\n"
        f"+ALLOWED_HOSTS += ['staging-{step}-{i}.internal']\n"
        f"+DEBUG = False\n"
        for i in range(16)
    ]
    return "TOOL git_diff\n" + "".join(hunks) + f"MARKER={marker}\n"


def _dump_sql(step: int, marker: str) -> str:
    rows = [
        f" Seq Scan on ledger_entries_{step}  (cost={100 + i}.00..{900 + i}.00 "
        f"rows={1200 + i} width=84) Filter: (batch_id = {8000 + step})"
        for i in range(22)
    ]
    return "TOOL explain_analyze\n" + "\n".join(rows) + f"\nMARKER={marker}\n"


def tool_dump(step: int, marker: str) -> str:
    generators = (_dump_nginx, _dump_stack, _dump_git, _dump_sql)
    return generators[(step - 1) % 4](step, marker)


def assistant_reply(step: int, status: str, marker: str) -> str:
    return json.dumps(
        {
            "thought": f"Processed tool dump for step {step}. Status={status}.",
            "proposed_status": status,
            "echo_marker": marker,
            "notes": "Would call ZeroRot_Update_State with the full scratchpad frame.",
        }
    )


def bounded_scratchpad(state: Dict[str, Any], step: int, status: str, last_tool: str) -> Dict[str, Any]:
    """Keep a fixed working set. Full tool dumps never enter the scratchpad."""
    next_state = json.loads(json.dumps(state))
    next_state["meta"]["step_counter"] = step + 1
    env = next_state.setdefault("environment_state", {})
    env["last_tool"] = last_tool
    env["last_status"] = status
    env["last_error_code"] = None if status == "HEALTHY" else "MIGRATION_NULL_REVISION"
    recent = env.get("recent_actions") or []
    recent = (recent + [f"{step}:{status}"])[-3:]
    env["recent_actions"] = recent
    tracking = next_state.setdefault("task_tracking", {})
    tracking["current_step"] = status
    return next_state


def run_benefit_demo(
    data_dir: str,
    steps: int = 50,
    session_id: str = "benefit_demo",
) -> Dict[str, Any]:
    blueprint, guardrails = ZeroRotTemplateGenerator.generate("devops", session_id)
    adapter = ZeroRotAdapter(
        initial_state=blueprint,
        immutable_paths=guardrails,
        session_id=session_id,
        data_dir=data_dir,
        workload_type="devops",
    )

    checkpoint_version = None
    checkpoint_state = None
    rollback_to = None
    turns: List[Tuple[str, str]] = []
    series: List[Dict[str, Any]] = []
    illegal_feedback = None

    for step in range(1, steps + 1):
        on_wrong_path = WRONG_PATH_START <= step <= WRONG_PATH_END
        marker = WRONG_MARKER if on_wrong_path else f"OK_STEP_{step}"
        dump = tool_dump(step, marker)
        status = "WRONG_PATH" if on_wrong_path else "HEALTHY"
        delta = (
            f"STEP {step}: {'recover staging deploy' if step > WRONG_PATH_END else 'continue staging deploy'}.\n"
            f"Latest tool output follows. Extract facts; do not retain the dump.\n\n{dump}"
        )

        if step == CHECKPOINT_STEP:
            checkpoint_version = adapter.current_version()
            checkpoint_state = adapter._read_state()

        next_state = bounded_scratchpad(adapter._read_state(), step, status, dump.split("\n", 1)[0])
        if on_wrong_path:
            next_state["environment_state"]["last_status"] = "WRONG_PATH"
            next_state["environment_state"]["wrong_path_note"] = WRONG_MARKER

        result = adapter.process_mutation_result(next_state)
        if not result.ok:
            raise RuntimeError(str(result))

        if step == WRONG_PATH_START:
            illegal = json.loads(json.dumps(adapter._read_state()))
            illegal["environment_state"]["target_host"] = "0.0.0.0"
            illegal_feedback = str(adapter.process_mutation_result(illegal))

        if step == WRONG_PATH_END:
            rollback_to = checkpoint_version
            adapter.rollback(checkpoint_version)
            recovered = bounded_scratchpad(
                adapter._read_state(), step, "HEALTHY", "rollback_restore"
            )
            recovered["environment_state"].pop("wrong_path_note", None)
            recovered["environment_state"]["last_status"] = "HEALTHY"
            recovered["environment_state"]["last_error_code"] = "MIGRATION_NULL_REVISION"
            recovered["task_tracking"]["current_step"] = "RECOVERED"
            adapter.process_mutation_result(recovered)

        # Fair frame: this turn's fat dump is the delta. Prior dumps are not re-injected.
        payload = adapter.inject_to_raw_payload(PERSONA, delta)
        harness_tokens = estimate_messages_tokens(payload)
        reply = assistant_reply(step, status, marker)
        turns.append((delta, reply))
        classic_payload = traditional_history(PERSONA, turns)
        classic_tokens = estimate_messages_tokens(classic_payload)
        harness_blob = "\n".join(message["content"] for message in payload)
        classic_blob = "\n".join(message["content"] for message in classic_payload)
        series.append(
            {
                "step": step,
                "harness_tokens": harness_tokens,
                "traditional_tokens": classic_tokens,
                "harness_messages": len(payload),
                "traditional_messages": len(classic_payload),
                "harness_has_wrong_marker": WRONG_MARKER in harness_blob,
                "traditional_has_wrong_marker": WRONG_MARKER in classic_blob,
                "harness_has_prior_dump": f"OK_STEP_{max(1, step - 1)}" in harness_blob and step > 1,
                "sqlite_version": adapter.current_version(),
                "on_wrong_path": on_wrong_path,
            }
        )

    restored = adapter._read_state()
    harness_tokens = [row["harness_tokens"] for row in series]
    traditional_tokens = [row["traditional_tokens"] for row in series]
    harness_cum = []
    trad_cum = []
    running_h = running_t = 0
    for row in series:
        running_h += row["harness_tokens"]
        running_t += row["traditional_tokens"]
        harness_cum.append(running_h)
        trad_cum.append(running_t)
        row["harness_cumulative_tokens"] = running_h
        row["traditional_cumulative_tokens"] = running_t

    after_rollback = [row for row in series if row["step"] > WRONG_PATH_END]
    results = {
        "estimator": "characters/4",
        "disclosure": (
            "Simulated agent loop using the real ZeroRotAdapter and SQLite store. "
            "No vendor model was called. Tool dumps are synthetic and sized like "
            "nginx / git / SQL / traceback output. Token counts are characters/4, "
            "not a vendor tokenizer. Dollar cost is not measured."
        ),
        "steps": steps,
        "checkpoint_step": CHECKPOINT_STEP,
        "checkpoint_version": checkpoint_version,
        "wrong_path_steps": [WRONG_PATH_START, WRONG_PATH_END],
        "wrong_marker": WRONG_MARKER,
        "rollback_to_version": rollback_to,
        "final_sqlite_version": adapter.current_version(),
        "final_status": restored.get("environment_state", {}).get("last_status"),
        "final_wrong_path_note": restored.get("environment_state", {}).get("wrong_path_note"),
        "checkpoint_last_status": (checkpoint_state or {}).get("environment_state", {}).get(
            "last_status"
        ),
        "illegal_mutation_rejected": bool(
            illegal_feedback and illegal_feedback.startswith("REJECTED")
        ),
        "illegal_mutation_feedback": illegal_feedback,
        "harness_tokens_first": harness_tokens[0],
        "harness_tokens_last": harness_tokens[-1],
        "harness_tokens_min": min(harness_tokens),
        "harness_tokens_max": max(harness_tokens),
        "traditional_tokens_first": traditional_tokens[0],
        "traditional_tokens_last": traditional_tokens[-1],
        "harness_growth_ratio": round(harness_tokens[-1] / max(harness_tokens[0], 1), 3),
        "traditional_growth_ratio": round(
            traditional_tokens[-1] / max(traditional_tokens[0], 1), 3
        ),
        "harness_cumulative_tokens": harness_cum[-1],
        "traditional_cumulative_tokens": trad_cum[-1],
        "cumulative_ratio": round(trad_cum[-1] / max(harness_cum[-1], 1), 3),
        "last_turn_ratio": round(traditional_tokens[-1] / max(harness_tokens[-1], 1), 3),
        "wrong_marker_in_harness_after_rollback": any(
            row["harness_has_wrong_marker"] for row in after_rollback
        ),
        "wrong_marker_in_traditional_after_rollback": any(
            row["traditional_has_wrong_marker"] for row in after_rollback
        ),
        "max_harness_messages": max(row["harness_messages"] for row in series),
        "final_traditional_messages": series[-1]["traditional_messages"],
        "series": series,
        "restored_environment": restored.get("environment_state"),
        "data_dir": data_dir,
        "scratchpad_export": adapter.state_file,
    }
    return results


def write_results(results: Dict[str, Any], path: str) -> None:
    slim = dict(results)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(slim, handle, indent=2)
        handle.write("\n")


def print_report(results: Dict[str, Any]) -> None:
    print("0(rot) BENEFIT DEMO — real harness, synthetic tool dumps")
    print("=" * 72)
    print(results["disclosure"])
    print()
    print(f"Turns: {results['steps']}")
    print(
        f"Last-turn tokens  harness {results['harness_tokens_first']} -> "
        f"{results['harness_tokens_last']}  (x{results['harness_growth_ratio']})"
    )
    print(
        f"Last-turn tokens  append-only {results['traditional_tokens_first']} -> "
        f"{results['traditional_tokens_last']}  (x{results['traditional_growth_ratio']})"
    )
    print(
        f"Cumulative billed tokens  harness {results['harness_cumulative_tokens']} vs "
        f"append-only {results['traditional_cumulative_tokens']}  "
        f"(x{results['cumulative_ratio']})"
    )
    print(
        f"Messages at last turn  harness {results['max_harness_messages']} vs "
        f"append-only {results['final_traditional_messages']}"
    )
    print()
    print(
        f"Checkpoint at step {results['checkpoint_step']} = SQLite v{results['checkpoint_version']}"
    )
    print(
        f"Wrong path steps {results['wrong_path_steps']} then rollback to v{results['rollback_to_version']}"
    )
    print(f"Restored last_status: {results['final_status']}")
    print(f"Wrong-path note after rollback: {results['final_wrong_path_note']}")
    print(
        f"Marker in harness after rollback: {results['wrong_marker_in_harness_after_rollback']}"
    )
    print(
        f"Marker still in append-only history: {results['wrong_marker_in_traditional_after_rollback']}"
    )
    print(f"Illegal target_host mutation rejected: {results['illegal_mutation_rejected']}")
    print(f"SQLite export: {results['scratchpad_export']}")


def main() -> None:
    data_dir = tempfile.mkdtemp(prefix="zerorot_benefit_")
    results = run_benefit_demo(data_dir=data_dir, steps=50)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), RESULTS_NAME)
    write_results(results, out)
    print_report(results)
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
