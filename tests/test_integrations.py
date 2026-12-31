#!/usr/bin/env python3
"""Tests for LangChain, Claude, and Pi integrations.

Validates that each integration intercepts growing transcripts,
returns bounded two-message payloads, and exposes query_fact.

No API keys or live model calls required.
"""

from __future__ import annotations

import json
import tempfile
import unittest

from zerorot.adapter import ZeroRotAdapter
from zerorot.integrations import (
    intercept_langchain_messages,
    intercept_claude_messages,
    ZeroRotClaudeMiddleware,
    create_claude_query_tool,
    execute_claude_query_tool,
    intercept_pi_messages,
    ZeroRotPiPlugin,
    create_pi_plugin_manifest,
)


class TestLangChainIntegration(unittest.TestCase):
    """Test LangChain integration without requiring langchain package."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.adapter = ZeroRotAdapter(
            initial_state={
                "meta": {"session_id": "lc-test"},
                "facts": {"api_key": "test-key"},
            },
            immutable_paths=["meta.session_id"],
            session_id="lc-test",
            data_dir=self.tmp.name,
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_intercept_langchain_messages_returns_two_messages(self):
        """Growing LangChain transcript is not forwarded."""
        messages = [
            {"role": "system", "content": "You are helpful"},
            {"role": "user", "content": "First request"},
            {"role": "assistant", "content": '{"status": "ok"}'},
            {"role": "user", "content": "Second request"},
            {"role": "assistant", "content": '{"status": "done"}'},
        ]
        
        payload, receipt = intercept_langchain_messages(
            self.adapter,
            messages,
            new_user_delta="Third request",
        )
        
        self.assertEqual(len(payload), 2)
        self.assertEqual(payload[0]["role"], "system")
        self.assertEqual(payload[1]["role"], "user")
        self.assertEqual(receipt.message_count, 2)
        
        # Prior transcript should not appear
        payload_text = "\n".join(m["content"] for m in payload)
        self.assertNotIn("First request", payload_text)
        self.assertNotIn("Second request", payload_text)
        self.assertIn("Third request", payload_text)

    def test_intercept_extracts_system_from_messages(self):
        """System message in transcript is extracted and used."""
        messages = [
            {"role": "system", "content": "Custom system prompt"},
            {"role": "user", "content": "Test"},
        ]
        
        payload, _ = intercept_langchain_messages(
            self.adapter,
            messages,
            new_user_delta="New test",
        )
        
        self.assertIn("Custom system prompt", payload[0]["content"])

    def test_intercept_many_turns_stays_bounded(self):
        """Message count stays 2 across many interceptions."""
        messages = []
        
        for i in range(20):
            messages.extend([
                {"role": "user", "content": f"Request {i}"},
                {"role": "assistant", "content": f'{{"turn": {i}}}'},
            ])
            
            payload, receipt = intercept_langchain_messages(
                self.adapter,
                messages,
                new_user_delta=f"Request {i+1}",
            )
            
            self.assertEqual(len(payload), 2)
            self.assertEqual(receipt.message_count, 2)

    def test_query_fact_accessible_through_adapter(self):
        """query_fact can be called through the adapter."""
        api_key = self.adapter.query_fact("facts.api_key")
        self.assertEqual(api_key, "test-key")


class TestClaudeIntegration(unittest.TestCase):
    """Test Claude integration without requiring Anthropic API."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.adapter = ZeroRotAdapter(
            initial_state={
                "meta": {"session_id": "claude-test"},
                "user": {"id": "u123", "name": "Alice"},
            },
            immutable_paths=["meta.session_id"],
            session_id="claude-test",
            data_dir=self.tmp.name,
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_intercept_claude_messages_returns_two_messages(self):
        """Growing Claude transcript is not forwarded."""
        conversation = [
            {"role": "user", "content": "What's my user ID?"},
            {"role": "assistant", "content": '{"user": {"id": "u123", "name": "Alice"}}'},
            {"role": "user", "content": "Thanks"},
            {"role": "assistant", "content": '{"acknowledged": true}'},
        ]
        
        payload, receipt = intercept_claude_messages(
            self.adapter,
            conversation,
            new_user_message="What's my name?",
        )
        
        self.assertEqual(len(payload), 2)
        self.assertEqual(receipt.message_count, 2)
        
        # Prior messages should not appear
        payload_text = "\n".join(m["content"] for m in payload)
        self.assertNotIn("What's my user ID", payload_text)
        self.assertNotIn("Thanks", payload_text)
        self.assertIn("What's my name", payload_text)

    def test_claude_middleware_tracks_receipts(self):
        """Middleware stores and exposes receipts."""
        middleware = ZeroRotClaudeMiddleware(self.adapter)
        
        conversation = [
            {"role": "user", "content": "First"},
            {"role": "assistant", "content": '{"ok": true}'},
        ]
        
        payload, receipt = middleware.prepare_messages(
            conversation,
            new_user_message="Second",
        )
        
        self.assertEqual(len(payload), 2)
        self.assertIsNotNone(middleware.get_last_receipt())
        self.assertEqual(middleware.get_last_receipt().message_count, 2)

    def test_claude_middleware_query_fact(self):
        """Middleware exposes query_fact."""
        middleware = ZeroRotClaudeMiddleware(self.adapter)
        
        user_id = middleware.query_fact("user.id")
        self.assertEqual(user_id, "u123")
        
        name = middleware.query_fact("user.name")
        self.assertEqual(name, "Alice")

    def test_create_claude_query_tool_definition(self):
        """Tool definition for Claude is valid."""
        tool_def = create_claude_query_tool(self.adapter)
        
        self.assertEqual(tool_def["name"], "query_zerorot_fact")
        self.assertIn("description", tool_def)
        self.assertIn("input_schema", tool_def)
        self.assertIn("properties", tool_def["input_schema"])
        self.assertIn("key", tool_def["input_schema"]["properties"])

    def test_execute_claude_query_tool(self):
        """Tool execution retrieves facts correctly."""
        result = execute_claude_query_tool(self.adapter, "user.id")
        self.assertEqual(result, "u123")
        
        result_with_version = execute_claude_query_tool(self.adapter, "user.id", version=1)
        self.assertEqual(result_with_version, "u123")

    def test_many_turns_stay_bounded_with_middleware(self):
        """Receipt confirms bounded growth across many Claude turns."""
        middleware = ZeroRotClaudeMiddleware(self.adapter)
        conversation = []
        
        for i in range(15):
            conversation.extend([
                {"role": "user", "content": f"Message {i}"},
                {"role": "assistant", "content": f'{{"turn": {i}}}'},
            ])
            
            payload, receipt = middleware.prepare_messages(
                conversation,
                new_user_message=f"Message {i+1}",
            )
            
            self.assertEqual(len(payload), 2)
            self.assertEqual(receipt.message_count, 2)


class TestPiIntegration(unittest.TestCase):
    """Test Pi plugin integration without requiring Pi API."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.adapter = ZeroRotAdapter(
            initial_state={
                "meta": {"session_id": "pi-test"},
                "project": {"name": "test-app", "status": "running"},
            },
            immutable_paths=["meta.session_id"],
            session_id="pi-test",
            data_dir=self.tmp.name,
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_intercept_pi_messages_returns_two_messages(self):
        """Growing Pi transcript is not forwarded."""
        conversation = [
            {"role": "user", "content": "What's the project name?"},
            {"role": "assistant", "content": '{"project": {"name": "test-app"}}'},
            {"role": "user", "content": "Check the status"},
            {"role": "assistant", "content": '{"project": {"status": "running"}}'},
        ]
        
        payload, receipt = intercept_pi_messages(
            self.adapter,
            conversation,
            new_user_input="What's the version?",
        )
        
        self.assertEqual(len(payload), 2)
        self.assertEqual(receipt.message_count, 2)
        
        # Prior messages should not appear
        payload_text = "\n".join(m["content"] for m in payload)
        self.assertNotIn("What's the project name", payload_text)
        self.assertNotIn("Check the status", payload_text)
        self.assertIn("What's the version", payload_text)

    def test_pi_plugin_intercept_conversation(self):
        """Plugin intercepts conversation correctly."""
        plugin = ZeroRotPiPlugin(self.adapter)
        
        conversation = [
            {"role": "user", "content": "First"},
            {"role": "assistant", "content": '{"ok": true}'},
        ]
        
        payload, receipt = plugin.intercept_conversation(
            conversation,
            new_user_input="Second",
        )
        
        self.assertEqual(len(payload), 2)
        self.assertEqual(receipt.message_count, 2)
        self.assertIsNotNone(plugin.get_last_receipt())

    def test_pi_plugin_get_tool_definitions(self):
        """Plugin returns valid tool definitions."""
        plugin = ZeroRotPiPlugin(self.adapter)
        tools = plugin.get_tool_definitions()
        
        self.assertGreater(len(tools), 0)
        
        query_tool = next((t for t in tools if t["name"] == "query_memory_fact"), None)
        self.assertIsNotNone(query_tool)
        self.assertIn("description", query_tool)
        self.assertIn("parameters", query_tool)

    def test_pi_plugin_execute_query_tool(self):
        """Plugin executes query_memory_fact tool correctly."""
        plugin = ZeroRotPiPlugin(self.adapter)
        
        result = plugin.execute_tool(
            "query_memory_fact",
            {"key": "project.name"},
        )
        
        self.assertIn("value", result)
        self.assertEqual(result["value"], "test-app")
        self.assertEqual(result["key"], "project.name")

    def test_pi_plugin_execute_receipt_tool(self):
        """Plugin executes get_memory_receipt tool correctly."""
        plugin = ZeroRotPiPlugin(self.adapter)
        
        # First intercept to generate a receipt
        plugin.intercept_conversation(
            [{"role": "user", "content": "test"}],
            new_user_input="test2",
        )
        
        result = plugin.execute_tool("get_memory_receipt", {})
        
        self.assertIn("message_count", result)
        self.assertEqual(result["message_count"], 2)

    def test_pi_plugin_query_fact_direct(self):
        """Plugin exposes query_fact directly."""
        plugin = ZeroRotPiPlugin(self.adapter)
        
        project_name = plugin.query_fact("project.name")
        self.assertEqual(project_name, "test-app")
        
        status = plugin.query_fact("project.status")
        self.assertEqual(status, "running")

    def test_create_pi_plugin_manifest(self):
        """Plugin manifest is valid."""
        manifest = create_pi_plugin_manifest(".zerorot")
        
        self.assertIn("name", manifest)
        self.assertIn("version", manifest)
        self.assertIn("tools", manifest)
        self.assertGreater(len(manifest["tools"]), 0)

    def test_many_turns_stay_bounded_with_plugin(self):
        """Receipt confirms bounded growth across many Pi turns."""
        plugin = ZeroRotPiPlugin(self.adapter)
        conversation = []
        
        for i in range(20):
            conversation.extend([
                {"role": "user", "content": f"Query {i}"},
                {"role": "assistant", "content": f'{{"step": {i}}}'},
            ])
            
            payload, receipt = plugin.intercept_conversation(
                conversation,
                new_user_input=f"Query {i+1}",
            )
            
            self.assertEqual(len(payload), 2)
            self.assertEqual(receipt.message_count, 2)


class TestIntegrationCrossPlatform(unittest.TestCase):
    """Test that all integrations behave consistently."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.adapter = ZeroRotAdapter(
            initial_state={
                "meta": {"session_id": "cross-test"},
                "shared_fact": "constant_value",
            },
            immutable_paths=["meta.session_id"],
            session_id="cross-test",
            data_dir=self.tmp.name,
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_all_integrations_return_same_bounded_payload(self):
        """LangChain, Claude, and Pi all produce 2-message payloads."""
        conversation = [
            {"role": "user", "content": "First"},
            {"role": "assistant", "content": '{"ok": true}'},
        ]
        
        lc_payload, lc_receipt = intercept_langchain_messages(
            self.adapter,
            conversation,
            new_user_delta="Test",
        )
        
        claude_payload, claude_receipt = intercept_claude_messages(
            self.adapter,
            conversation,
            new_user_message="Test",
        )
        
        pi_payload, pi_receipt = intercept_pi_messages(
            self.adapter,
            conversation,
            new_user_input="Test",
        )
        
        self.assertEqual(len(lc_payload), 2)
        self.assertEqual(len(claude_payload), 2)
        self.assertEqual(len(pi_payload), 2)
        
        self.assertEqual(lc_receipt.message_count, 2)
        self.assertEqual(claude_receipt.message_count, 2)
        self.assertEqual(pi_receipt.message_count, 2)

    def test_all_integrations_expose_query_fact(self):
        """All integrations can query facts without dumping ledger."""
        # LangChain through adapter
        lc_result = self.adapter.query_fact("shared_fact")
        self.assertEqual(lc_result, "constant_value")
        
        # Claude through middleware
        claude_middleware = ZeroRotClaudeMiddleware(self.adapter)
        claude_result = claude_middleware.query_fact("shared_fact")
        self.assertEqual(claude_result, "constant_value")
        
        # Pi through plugin
        pi_plugin = ZeroRotPiPlugin(self.adapter)
        pi_result = pi_plugin.query_fact("shared_fact")
        self.assertEqual(pi_result, "constant_value")


if __name__ == "__main__":
    unittest.main()
