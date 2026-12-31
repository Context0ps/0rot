#!/usr/bin/env python3
import json
import tempfile
import unittest

from zerorot.cli import ZeroRotCLI
from zerorot.jsonutil import parse_llm_json


class TestJsonExtraction(unittest.TestCase):
    def test_fenced_json(self):
        raw = "Sure!\n```json\n{\"a\": 1}\n```\nhope that helps"
        self.assertEqual(parse_llm_json(raw), {"a": 1})

    def test_prose_wrapped_object(self):
        raw = "Here is the frame: {\"meta\": {\"session_id\": \"x\"}} thanks"
        self.assertEqual(parse_llm_json(raw)["meta"]["session_id"], "x")

    def test_empty_payload_errors(self):
        with self.assertRaises(ValueError):
            parse_llm_json("   ")


class TestZeroRotCLI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cli = ZeroRotCLI(session_id="cli-test", data_dir=self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_tool_call_accepts_markdown_fence(self):
        state = self.cli.engine._read_state()
        state["runtime_state"]["execution_status"] = "FROM_FENCE"
        raw = f"```json\n{json.dumps(state)}\n```"
        feedback = self.cli.handle_tool_invocation(raw)
        self.assertIn("SUCCESS", feedback)
        self.assertEqual(
            self.cli.engine._read_state()["runtime_state"]["execution_status"],
            "FROM_FENCE",
        )

    def test_invalid_json_returns_error_string(self):
        feedback = self.cli.handle_tool_invocation("not json at all {")
        self.assertTrue(feedback.startswith("ERROR:"))

    def test_cli_rollback(self):
        state = self.cli.engine._read_state()
        state["runtime_state"]["execution_status"] = "LATER"
        self.cli.handle_tool_invocation(json.dumps(state))
        text = self.cli.rollback(1)
        self.assertIn("SUCCESS", text)
        self.assertEqual(
            self.cli.engine._read_state()["runtime_state"]["execution_status"],
            "INITIALIZED",
        )


if __name__ == "__main__":
    unittest.main()
