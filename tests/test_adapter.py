#!/usr/bin/env python3
import json
import tempfile
import unittest

from core.adapter import ZeroRotAdapter, ZeroRotHEVSEngine
from core.templates import ZeroRotTemplateGenerator


class TestZeroRotAdapter(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        schema, guardrails = ZeroRotTemplateGenerator.generate("generic_loop", "sess-1")
        self.schema = schema
        self.guardrails = guardrails
        self.adapter = ZeroRotAdapter(
            initial_state=schema,
            immutable_paths=guardrails,
            session_id="sess-1",
            data_dir=self.tmp.name,
            workload_type="generic_loop",
        )

    def tearDown(self):
        self.tmp.cleanup()

    def _valid_update(self, **runtime):
        state = json.loads(json.dumps(self.adapter._read_state()))
        state["meta"]["step_counter"] = state["meta"]["step_counter"] + 1
        state["runtime_state"]["execution_status"] = runtime.get("status", "RUNNING")
        return state

    def test_successful_mutation_updates_sqlite_head(self):
        result = self.adapter.process_mutation_result(self._valid_update())
        self.assertTrue(result.ok)
        self.assertEqual(result.status, "SUCCESS")
        self.assertEqual(self.adapter.current_version(), 2)
        self.assertEqual(self.adapter._read_state()["runtime_state"]["execution_status"], "RUNNING")

    def test_immutable_session_id_is_rejected_with_template_hint(self):
        bad = self._valid_update()
        bad["meta"]["session_id"] = "HACKED"
        result = self.adapter.process_mutation_result(bad)
        self.assertFalse(result.ok)
        self.assertEqual(result.status, "REJECTED")
        text = str(result)
        self.assertIn("HINT:", text)
        self.assertIn("CURRENT_VALID_STATE", text)
        self.assertIn("sess-1", text)
        self.assertEqual(self.adapter._read_state()["meta"]["session_id"], "sess-1")
        self.assertEqual(self.adapter.current_version(), 1)

    def test_removing_immutable_path_is_rejected(self):
        bad = {
            "runtime_state": {"execution_status": "GONE"},
            "task_tracking": {},
        }
        result = self.adapter.process_mutation_result(bad)
        self.assertEqual(result.status, "REJECTED")
        self.assertIn("meta.session_id", str(result))

    def test_non_object_payload_is_error(self):
        result = self.adapter.process_mutation_result([1, 2, 3])  # type: ignore[arg-type]
        self.assertEqual(result.status, "ERROR")

    def test_hard_erase_payload_is_exactly_two_messages(self):
        payload = self.adapter.inject_to_raw_payload("persona", "do work")
        self.assertEqual(len(payload), 2)
        self.assertEqual(payload[0]["role"], "system")
        self.assertEqual(payload[1]["role"], "user")
        self.assertIn("VALIDATED_SCRATCHPAD_STATE", payload[1]["content"])
        self.assertIn("NEW_DELTA_INPUT", payload[1]["content"])

    def test_prior_turn_text_is_not_reinjected(self):
        secret = "UNIQUE_TURN_PHRASE_SHOULD_NOT_LEAK"
        self.adapter.inject_to_raw_payload("persona", secret)
        later = self.adapter.inject_to_raw_payload("persona", "second delta only")
        blob = "\n".join(message["content"] for message in later)
        self.assertNotIn(secret, blob)
        self.assertIn("second delta only", blob)

    def test_rollback_restores_exact_state(self):
        before = self.adapter._read_state()
        self.adapter.process_mutation(self._valid_update(status="WRONG_PATH"))
        restored = self.adapter.rollback(1)
        self.assertEqual(restored, before)
        self.assertEqual(self.adapter._read_state(), before)

    def test_langchain_kwarg_alias_is_accepted(self):
        result = self.adapter.process_mutation_result(
            proposed_new_state=self._valid_update(status="VIA_ALIAS")
        )
        self.assertTrue(result.ok)
        self.assertEqual(self.adapter._read_state()["runtime_state"]["execution_status"], "VIA_ALIAS")

    def test_stale_update_is_rejected_instead_of_overwriting_newer_state(self):
        other = ZeroRotAdapter(session_id="sess-1", data_dir=self.tmp.name)
        newer = self._valid_update(status="NEWER")
        stale = other._read_state()
        stale_version = other.current_version()
        stale["meta"]["step_counter"] = 2
        stale["runtime_state"]["execution_status"] = "STALE"

        self.assertTrue(self.adapter.process_mutation_result(newer).ok)
        result = other.process_mutation_result(stale, expected_version=stale_version)

        self.assertEqual(result.status, "ERROR")
        self.assertIn("Concurrent update rejected", result.message)
        self.assertEqual(self.adapter._read_state()["runtime_state"]["execution_status"], "NEWER")

    def test_payload_uses_compact_json_for_state(self):
        payload, state_version = self.adapter.assemble_payload_with_version("persona", "do work")
        self.assertIn('"meta":{"session_id":"sess-1"', payload[1]["content"])
        self.assertEqual(state_version, 1)
        self.assertIn("=== STATE_VERSION ===\n1", payload[1]["content"])

    def test_hevs_engine_wrapper_round_trip(self):
        engine = ZeroRotHEVSEngine(
            data_dir=self.tmp.name,
            session_id="hevs-wrap",
            initial_state={"meta": {"session_id": "hevs-wrap"}, "n": 1},
            immutable_paths=["meta.session_id"],
        )
        payload = engine.hard_erase_and_assemble("sys", "delta")
        self.assertEqual(len(payload), 2)
        feedback = engine.validate_and_commit(
            {"meta": {"session_id": "hevs-wrap"}, "n": 2},
            ["meta.session_id"],
        )
        self.assertIn("SUCCESS", feedback)
        blocked = engine.validate_and_commit(
            {"meta": {"session_id": "nope"}, "n": 3},
            ["meta.session_id"],
        )
        self.assertIn("REJECTED", blocked)


class TestStatelessSubagent(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.adapter = ZeroRotAdapter(
            initial_state={"meta": {"session_id": "parent"}, "note": "parent-only"},
            immutable_paths=["meta.session_id"],
            session_id="parent",
            data_dir=self.tmp.name,
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_child_session_is_isolated(self):
        captured = {}

        def executor(payload):
            captured["payload"] = payload
            return "child-done"

        raw = self.adapter.spawn_stateless_subagent("slice work", ["missing"], executor=executor)
        result = json.loads(raw)
        self.assertFalse(result["parent_history_included"])
        self.assertEqual(result["payload_message_count"], 2)
        self.assertEqual(result["output"], "child-done")
        self.assertNotEqual(result["child_session_id"], "parent")
        child_blob = "\n".join(message["content"] for message in captured["payload"])
        self.assertNotIn("parent-only", child_blob)
        self.assertIn("slice work", child_blob)
        self.assertEqual(self.adapter._read_state()["note"], "parent-only")


if __name__ == "__main__":
    unittest.main()
