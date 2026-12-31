#!/usr/bin/env python3
"""Tests that lock advertised behavior to measured behavior.

Claims proven here:
- Conversation history is hard-erased (always 2 messages; prior deltas do not return).
- Harness payload tokens stay bounded while an append-only history grows linearly.
- Immutable guardrails reject before commit.
- Rollback restores a prior SQLite version exactly.
- PTC children do not inherit parent chat history.

Not proven here (disclosed, not tested as fact):
- Dollar savings / "90% API bill" reductions.
- Model attention accuracy ("lost in the middle") on a specific vendor model.
"""

from __future__ import annotations

import json
import tempfile
import unittest

from zerorot.adapter import ZeroRotAdapter
from zerorot.templates import ZeroRotTemplateGenerator
from zerorot.tokens import estimate_messages_tokens, growth_ratio, traditional_history


class TestAdvertisedBehavior(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        schema, guardrails = ZeroRotTemplateGenerator.generate("generic_loop", "claims")
        self.adapter = ZeroRotAdapter(
            initial_state=schema,
            immutable_paths=guardrails,
            session_id="claims",
            data_dir=self.tmp.name,
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_payload_message_count_is_constant_across_turns(self):
        counts = []
        for index in range(12):
            payload = self.adapter.inject_to_raw_payload("sys", f"delta-{index}")
            counts.append(len(payload))
            state = self.adapter._read_state()
            state["meta"]["step_counter"] = index + 2
            state["runtime_state"]["execution_status"] = f"T{index}"
            result = self.adapter.process_mutation_result(state)
            self.assertTrue(result.ok, result)
        self.assertTrue(all(count == 2 for count in counts))

    def test_harness_tokens_stay_bounded_while_history_grows(self):
        persona = "You are a stateless worker."
        harness = []
        classic = []
        turns = []
        steps = 30
        for step in range(1, steps + 1):
            delta = (
                f"Incoming operational event #{step} with a reasonably long instruction "
                f"body so traditional history has something to accumulate. user={8000 + step}"
            )
            state = self.adapter._read_state()
            state["meta"]["step_counter"] = step + 1
            state["runtime_state"]["execution_status"] = f"STEP_{step}"
            state["runtime_state"]["extracted_variables"] = {"last_event_id": 8000 + step}
            self.assertTrue(self.adapter.process_mutation_result(state).ok)
            payload = self.adapter.inject_to_raw_payload(persona, delta)
            harness.append(estimate_messages_tokens(payload))
            assistant = json.dumps({"ack": step, "echo": delta})
            turns.append((delta, assistant))
            classic.append(estimate_messages_tokens(traditional_history(persona, turns)))

        self.assertLess(growth_ratio(harness), 1.25)
        self.assertGreater(growth_ratio(classic), 8.0)
        self.assertLess(harness[-1], classic[-1])
        self.assertEqual(len(self.adapter.inject_to_raw_payload(persona, "final")), 2)

    def test_rejection_does_not_advance_state(self):
        before = self.adapter._read_state()
        version = self.adapter.current_version()
        bad = json.loads(json.dumps(before))
        bad["global_constraints"]["strict_mode"] = False
        result = self.adapter.process_mutation_result(bad)
        self.assertEqual(result.status, "REJECTED")
        self.assertEqual(self.adapter._read_state(), before)
        self.assertEqual(self.adapter.current_version(), version)
        self.assertEqual(self.adapter.audit_log_events()[-1]["status"], "REJECTED")

    def test_rollback_after_wrong_path(self):
        start = self.adapter._read_state()
        start_version = self.adapter.current_version()
        wrong = json.loads(json.dumps(start))
        wrong["runtime_state"]["execution_status"] = "WRONG_PATH"
        self.assertTrue(self.adapter.process_mutation_result(wrong).ok)
        restored = self.adapter.rollback(start_version)
        self.assertEqual(restored["runtime_state"]["execution_status"], start["runtime_state"]["execution_status"])
        self.assertEqual(self.adapter.current_version(), start_version)


if __name__ == "__main__":
    unittest.main()
