#!/usr/bin/env python3
"""Four-profile 0(rot) simulation: hard-erase payloads, mutations, PTC, rollback."""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from zerorot.adapter import ZeroRotAdapter
from zerorot.ontology_compiler import ZeroRotOntologyCompiler
from zerorot.templates import ZeroRotTemplateGenerator
from zerorot.tokens import estimate_messages_tokens, traditional_history


DEMO_VAULT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "demo_vault")


def _print_header(title: str) -> None:
    print(f"\n[BOOTING INSTANCE]: {title}")
    print("-" * 65)


def execute_industry_demo(
    data_dir: str,
    workload_name: str,
    test_input: str,
    valid_mutation: dict,
    subagent_task: str = None,
    subagent_seeds: list = None,
    illegal_mutation: dict = None,
) -> dict:
    _print_header(f"{workload_name.upper()} SUITE")

    blueprint, guardrails = ZeroRotTemplateGenerator.generate(
        workload_name, f"demo_{workload_name}"
    )
    adapter = ZeroRotAdapter(
        initial_state=blueprint,
        immutable_paths=guardrails,
        session_id=f"demo_{workload_name}",
        data_dir=data_dir,
        workload_type=workload_name,
        vault_path=DEMO_VAULT,
    )

    payload = adapter.inject_to_raw_payload(
        system_persona=f"You are a specialized enterprise engine for {workload_name}.",
        user_prompt=test_input,
    )
    metrics = adapter.payload_metrics(
        system_persona=f"You are a specialized enterprise engine for {workload_name}.",
        user_prompt=test_input,
    )
    print(f"Context payload messages: {len(payload)} (hard-erase bound is 2)")
    print(f"Token estimate for this turn: {metrics['token_estimate']}")

    if subagent_task and subagent_seeds:
        print("\n[Harness Action]: Spawning isolated PTC sub-agent...")
        print(f"   Task: '{subagent_task}'")
        print(f"   Ontology seeds: {subagent_seeds}")
        sub_result = adapter.spawn_stateless_subagent(subagent_task, subagent_seeds)
        parsed = json.loads(sub_result)
        print(f"   Child session: {parsed['child_session_id']}")
        print(f"   Parent history included: {parsed['parent_history_included']}")
        print(f"   Knowledge keys: {parsed['knowledge_slice_keys']}")
        if "runtime_state" in valid_mutation:
            valid_mutation["runtime_state"].setdefault("extracted_variables", {})[
                "subagent_summary"
            ] = parsed["output"]
        elif "environment_state" in valid_mutation:
            valid_mutation["environment_state"]["active_file_buffer"] = parsed["output"]

    print("\n[Test 1]: Compliant state mutation...")
    success = adapter.process_mutation(valid_mutation)
    print(f"Harness response: {success}")

    rejection = None
    if illegal_mutation:
        print("\n[Test 2]: Illegal immutable-path mutation...")
        rejection = adapter.process_mutation(illegal_mutation)
        print(f"Harness response:\n{rejection}")

    after = adapter.payload_metrics(
        system_persona=f"You are a specialized enterprise engine for {workload_name}.",
        user_prompt=test_input,
    )
    print(f"\nSQLite version head: {adapter.current_version()}")
    print(f"Scratchpad export: {adapter.state_file}")
    print("=" * 65)
    return {
        "workload": workload_name,
        "messages": len(payload),
        "tokens_before": metrics["token_estimate"],
        "tokens_after": after["token_estimate"],
        "success": success,
        "rejection": rejection,
        "version": adapter.current_version(),
    }


def run_token_curve(data_dir: str, steps: int = 40) -> None:
    _print_header("TOKEN CURVE: HARNESS vs APPEND-ONLY HISTORY")
    blueprint, guardrails = ZeroRotTemplateGenerator.generate("generic_loop", "token_curve")
    adapter = ZeroRotAdapter(
        initial_state=blueprint,
        immutable_paths=guardrails,
        session_id="token_curve",
        data_dir=data_dir,
        workload_type="generic_loop",
    )
    persona = "You are a stateless 0(rot) worker."
    harness_tokens = []
    traditional_tokens = []
    turns = []
    for step in range(1, steps + 1):
        delta = f"Process inbound event #{step}: user_id={9000 + step}"
        state = adapter._read_state()
        state["meta"]["step_counter"] = step + 1
        state["runtime_state"]["execution_status"] = f"STEP_{step}"
        state["runtime_state"]["extracted_variables"] = {"last_event": delta}
        adapter.process_mutation(state)
        payload = adapter.inject_to_raw_payload(persona, delta)
        harness_tokens.append(estimate_messages_tokens(payload))
        assistant = json.dumps({"ack": step, "status": "ok"})
        turns.append((delta, assistant))
        traditional_tokens.append(
            estimate_messages_tokens(traditional_history(persona, turns))
        )

    print(f"Steps: {steps}")
    print(f"Harness tokens turn 1 -> {steps}: {harness_tokens[0]} -> {harness_tokens[-1]}")
    print(
        f"Append-only tokens turn 1 -> {steps}: "
        f"{traditional_tokens[0]} -> {traditional_tokens[-1]}"
    )
    print(
        f"Harness growth ratio: {harness_tokens[-1] / harness_tokens[0]:.3f} "
        "(bounded; conversation history is not appended)"
    )
    print(
        f"Append-only growth ratio: {traditional_tokens[-1] / traditional_tokens[0]:.3f} "
        "(linear in turn count)"
    )
    print("Disclosure: estimates use characters/4, not a vendor tokenizer.")
    print("=" * 65)


def run_rollback_demo(data_dir: str) -> None:
    _print_header("ROLLBACK DEMO")
    blueprint, guardrails = ZeroRotTemplateGenerator.generate("generic_loop", "rollback_demo")
    adapter = ZeroRotAdapter(
        initial_state=blueprint,
        immutable_paths=guardrails,
        session_id="rollback_demo",
        data_dir=data_dir,
        workload_type="generic_loop",
    )
    v1 = adapter.current_version()
    state = adapter._read_state()
    state["runtime_state"]["execution_status"] = "WENT_DOWN_WRONG_PATH"
    adapter.process_mutation(state)
    v2 = adapter.current_version()
    restored = adapter.rollback(v1)
    print(f"Committed wrong-path version {v2}, rolled back to {v1}.")
    print(f"Restored execution_status: {restored['runtime_state']['execution_status']}")
    print("=" * 65)


def main() -> None:
    print("0(rot) UNIVERSAL DEMO ENGINE (SQLite HEVS + PTC + TOKEN CURVE)")
    print("=" * 73)

    data_dir = tempfile.mkdtemp(prefix="zerorot_demo_")
    compiler = ZeroRotOntologyCompiler(vault_path=DEMO_VAULT, data_dir=data_dir)
    compiler.parse_obsidian_vault()
    ok, message = compiler.compile()
    print(f"Ontology: {message}")
    if not ok:
        shutil.rmtree(data_dir, ignore_errors=True)
        sys.exit(1)

    try:
        execute_industry_demo(
            data_dir=data_dir,
            workload_name="generic_loop",
            test_input="Draft social media promotion array for the new campaign.",
            valid_mutation={
                "meta": {
                    "session_id": "demo_generic_loop",
                    "workflow_type": "GENERIC_LOOP",
                    "step_counter": 2,
                },
                "global_constraints": {"strict_mode": True},
                "runtime_state": {
                    "execution_status": "ASSETS_GENERATED",
                    "extracted_variables": {"tweet_draft": "Hello World!"},
                },
                "task_tracking": {
                    "completed_tasks": ["analyze_input"],
                    "current_task": "process_subtask",
                    "pending_tasks": ["finalize_output"],
                },
            },
            illegal_mutation={
                "meta": {
                    "session_id": "HACKED",
                    "workflow_type": "GENERIC_LOOP",
                    "step_counter": 2,
                },
                "global_constraints": {"strict_mode": True},
                "runtime_state": {"execution_status": "ASSETS_GENERATED", "extracted_variables": {}},
                "task_tracking": {
                    "completed_tasks": [],
                    "current_task": "START",
                    "pending_tasks": [],
                },
            },
        )

        execute_industry_demo(
            data_dir=data_dir,
            workload_name="devops",
            test_input="Identify service gaps and deploy script upgrades.",
            subagent_task="Audit django/db/models/compiler.py for hidden null-pointer vulnerabilities",
            subagent_seeds=["query_compiler", "base_model"],
            valid_mutation={
                "meta": {
                    "session_id": "demo_devops",
                    "workflow_type": "DEVOPS_AUTOMATION",
                    "step_counter": 2,
                },
                "global_constraints": {
                    "allowed_environments": ["staging", "development"],
                    "forbidden_commands": ["rm -rf /", "mkfs", "dd"],
                    "max_retry_threshold": 3,
                },
                "environment_state": {
                    "target_host": "10.0.4.12",
                    "active_directory": "/var/www/app",
                    "service_statuses": {"nginx": "RUNNING", "postgresql": "RUNNING"},
                    "active_file_buffer": "Pending updates",
                },
                "task_tracking": {
                    "completed_commands": ["CHECK_DEPENDENCIES"],
                    "current_step": "pull_latest_git",
                    "backlog_steps": ["run_migrations"],
                },
            },
        )

        execute_industry_demo(
            data_dir=data_dir,
            workload_name="customer_support",
            test_input="Route VIP ticket TKT-88421 after PII scrub.",
            valid_mutation={
                "meta": {
                    "session_id": "demo_customer_support",
                    "workflow_type": "SUPPORT_ROUTING_RESOLVER",
                    "step_counter": 2,
                },
                "global_constraints": {
                    "sla_timeout_minutes": 15,
                    "compliance_pii_scrubbing": True,
                    "escalation_tier_max": 3,
                },
                "ticket_context": {
                    "ticket_id": "TKT-88421",
                    "customer_tier": "VIP_PLATINUM",
                    "sentiment_score": "DEESCALATING",
                    "resolved_issues": ["pii_scrubbed"],
                    "internal_notes_summary": "Ready for knowledge lookup.",
                },
                "task_tracking": {
                    "completed_actions": ["SCRUB_PII"],
                    "current_action": "classify_intent",
                    "next_actions": ["query_knowledge_base", "draft_reply", "dispatch_to_crm"],
                },
            },
        )

        execute_industry_demo(
            data_dir=data_dir,
            workload_name="financial_risk",
            test_input="Fetch ledger entries and compute current exposure.",
            valid_mutation={
                "meta": {
                    "session_id": "demo_financial_risk",
                    "workflow_type": "FINANCIAL_RISK_AUDIT",
                    "step_counter": 2,
                },
                "global_constraints": {
                    "max_drawdown_tolerance_percent": 2.50,
                    "whitelisted_counterparties": ["CLEAR_STREAM_01", "NEXUS_CAPITAL"],
                    "restricted_asset_classes": ["HIGH_YIELD_JUNK"],
                },
                "ledger_state": {
                    "available_capital_usdc": 1500000.00,
                    "allocated_positions": {"USDC_SPOT": 250000.0},
                    "risk_exposure_score": 0.16,
                    "flagged_anomalies": [],
                },
                "task_tracking": {
                    "audited_accounts": ["LEDGER_PRIMARY"],
                    "current_stage": "cross_reference_receipts",
                    "pending_stages": ["calculate_exposure", "generate_compliance_report"],
                },
            },
        )

        run_token_curve(data_dir)
        run_rollback_demo(data_dir)
        print(f"\nDemo artifacts (SQLite + exports): {data_dir}")
        print("This directory is left in place so you can inspect zerorot.db.")
    except Exception:
        shutil.rmtree(data_dir, ignore_errors=True)
        raise


if __name__ == "__main__":
    main()
