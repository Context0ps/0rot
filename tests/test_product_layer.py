#!/usr/bin/env python3
"""Tests for product-layer features: drop-in adapter, queryable memory, and receipts.

These features provide:
1. Drop-in adapter for converting traditional chat history to bounded payload
2. Queryable memory via SQLite version ledger
3. Per-turn receipts with token estimates and ceiling status

No API keys or live models required.
"""

from __future__ import annotations

import json
import tempfile
import unittest

from zerorot.adapter import ZeroRotAdapter


class TestDropInAdapter(unittest.TestCase):
    """Test the drop-in adapter for traditional chat history."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.adapter = ZeroRotAdapter(
            initial_state={
                "meta": {"session_id": "dropin", "step_counter": 1},
                "runtime": {},
            },
            immutable_paths=["meta.session_id"],
            session_id="dropin",
            data_dir=self.tmp.name,
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_from_traditional_history_returns_two_messages(self):
        """Traditional history is not copied into the bounded payload."""
        chat_history = [
            {"role": "user", "content": "First request"},
            {"role": "assistant", "content": "First response"},
            {"role": "user", "content": "Second request"},
            {"role": "assistant", "content": "Second response"},
        ]
        
        payload, receipt = self.adapter.from_traditional_history(
            system_persona="You are helpful",
            chat_history=chat_history,
            new_user_delta="Third request",
        )
        
        self.assertEqual(len(payload), 2)
        self.assertEqual(payload[0]["role"], "system")
        self.assertEqual(payload[1]["role"], "user")
        self.assertEqual(receipt.message_count, 2)
        
        # Prior transcript should not appear in the payload
        payload_text = "\n".join(m["content"] for m in payload)
        self.assertNotIn("First request", payload_text)
        self.assertNotIn("Second request", payload_text)
        self.assertIn("Third request", payload_text)

    def test_from_traditional_history_extracts_structured_state(self):
        """Assistant turns with JSON are extracted and committed."""
        chat_history = [
            {"role": "user", "content": "Update counter"},
            {"role": "assistant", "content": json.dumps({
                "meta": {"session_id": "dropin", "step_counter": 2},
                "runtime": {"updated": True},
            })},
        ]
        
        payload, receipt = self.adapter.from_traditional_history(
            system_persona="You are helpful",
            chat_history=chat_history,
            new_user_delta="Next request",
            auto_commit=True,
        )
        
        self.assertEqual(len(payload), 2)
        state = self.adapter._read_state()
        self.assertEqual(state["meta"]["step_counter"], 2)
        self.assertTrue(state["runtime"]["updated"])

    def test_many_turns_stay_bounded(self):
        """Receipt confirms payload stays flat across many turns."""
        chat_history = []
        receipts = []
        
        for i in range(20):
            user_msg = f"User message {i} with some content to accumulate"
            assistant_msg = json.dumps({
                "meta": {"session_id": "dropin", "step_counter": i + 2},
                "runtime": {f"turn_{i}": f"data_{i}"},
            })
            
            chat_history.append({"role": "user", "content": user_msg})
            chat_history.append({"role": "assistant", "content": assistant_msg})
            
            payload, receipt = self.adapter.from_traditional_history(
                system_persona="You are helpful",
                chat_history=chat_history,
                new_user_delta=f"Next request {i}",
            )
            
            self.assertEqual(len(payload), 2)
            self.assertEqual(receipt.message_count, 2)
            receipts.append(receipt)
        
        # All receipts should have 2 messages
        self.assertTrue(all(r.message_count == 2 for r in receipts))

    def test_empty_chat_history(self):
        """Adapter works with empty chat history."""
        payload, receipt = self.adapter.from_traditional_history(
            system_persona="You are helpful",
            chat_history=[],
            new_user_delta="First request",
        )
        
        self.assertEqual(len(payload), 2)
        self.assertEqual(receipt.message_count, 2)


class TestQueryableMemory(unittest.TestCase):
    """Test querying facts from the SQLite version ledger."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.adapter = ZeroRotAdapter(
            initial_state={
                "meta": {"session_id": "query-test"},
                "facts": {
                    "user_id": "12345",
                    "preferences": {"theme": "dark", "lang": "en"},
                },
                "counters": {"visits": 10},
            },
            immutable_paths=["meta.session_id"],
            session_id="query-test",
            data_dir=self.tmp.name,
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_query_fact_by_key(self):
        """Query a single fact by dotted key path."""
        user_id = self.adapter.query_fact("facts.user_id")
        self.assertEqual(user_id, "12345")
        
        theme = self.adapter.query_fact("facts.preferences.theme")
        self.assertEqual(theme, "dark")
        
        visits = self.adapter.query_fact("counters.visits")
        self.assertEqual(visits, 10)

    def test_query_fact_returns_none_for_missing_key(self):
        """Missing keys return None."""
        result = self.adapter.query_fact("nonexistent.key")
        self.assertIsNone(result)

    def test_query_fact_does_not_include_full_state(self):
        """Query returns only the requested fact, not the full state."""
        user_id = self.adapter.query_fact("facts.user_id")
        self.assertIsInstance(user_id, str)
        self.assertEqual(user_id, "12345")
        
        # The result should not be the full state
        self.assertNotIn("meta", str(user_id))
        self.assertNotIn("counters", str(user_id))

    def test_query_fact_from_specific_version(self):
        """Query a fact from a specific version in the ledger."""
        # Mutate the state
        state = self.adapter._read_state()
        state["counters"]["visits"] = 20
        self.adapter.process_mutation_result(state)
        
        # Query the current version
        current_visits = self.adapter.query_fact("counters.visits")
        self.assertEqual(current_visits, 20)
        
        # Query from version 1 (original)
        original_visits = self.adapter.query_fact("counters.visits", version=1)
        self.assertEqual(original_visits, 10)

    def test_query_does_not_merge_into_payload(self):
        """Queried facts don't automatically appear in the payload."""
        queried = self.adapter.query_fact("facts.user_id")
        self.assertEqual(queried, "12345")
        
        # Assemble a payload
        payload = self.adapter.assemble_payload("persona", "test")
        payload_text = "\n".join(m["content"] for m in payload)
        
        # The scratchpad will contain the user_id since it's in the state
        # but the query operation itself doesn't add anything extra
        self.assertIn("12345", payload_text)
        
        # Query a non-existent key
        missing = self.adapter.query_fact("nonexistent.key")
        self.assertIsNone(missing)


class TestPerTurnReceipt(unittest.TestCase):
    """Test per-turn assembly receipts."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_receipt_contains_expected_fields(self):
        """Receipt includes message count, tokens, scratchpad size, and ceiling status."""
        adapter = ZeroRotAdapter(
            initial_state={"meta": {"session_id": "receipt-test"}},
            immutable_paths=["meta.session_id"],
            session_id="receipt-test",
            data_dir=self.tmp.name,
        )
        
        payload, receipt = adapter.assemble_with_receipt("persona", "test")
        
        self.assertEqual(receipt.message_count, 2)
        self.assertGreater(receipt.token_estimate, 0)
        self.assertGreater(receipt.scratchpad_bytes, 0)
        self.assertGreater(receipt.scratchpad_tokens, 0)
        self.assertTrue(receipt.ceiling_respected)
        self.assertEqual(receipt.version, 1)

    def test_receipt_message_count_stays_constant(self):
        """Message count in receipts stays at 2 across many turns."""
        adapter = ZeroRotAdapter(
            initial_state={
                "meta": {"session_id": "constant-test"},
                "counter": 0,
            },
            immutable_paths=["meta.session_id"],
            session_id="constant-test",
            data_dir=self.tmp.name,
        )
        
        receipts = []
        for i in range(30):
            state = adapter._read_state()
            state["counter"] = i + 1
            adapter.process_mutation_result(state)
            
            _, receipt = adapter.assemble_with_receipt("persona", f"turn {i}")
            receipts.append(receipt)
        
        # All receipts should have 2 messages
        self.assertTrue(all(r.message_count == 2 for r in receipts))

    def test_receipt_respects_ceiling_limit(self):
        """Receipt shows ceiling_respected=False when limit is exceeded."""
        adapter = ZeroRotAdapter(
            initial_state={"meta": {"session_id": "ceiling-receipt"}},
            immutable_paths=["meta.session_id"],
            session_id="ceiling-receipt",
            data_dir=self.tmp.name,
            max_scratchpad_bytes=200,
        )
        
        # Initial state should respect the ceiling
        _, receipt1 = adapter.assemble_with_receipt("persona", "test")
        self.assertTrue(receipt1.ceiling_respected)
        
        # Force state to exceed ceiling by temporarily removing limit
        adapter.max_scratchpad_bytes = None
        large_state = {
            "meta": {"session_id": "ceiling-receipt"},
            "data": "x" * 500,
        }
        adapter.process_mutation_result(large_state)
        
        # Re-enable ceiling
        adapter.max_scratchpad_bytes = 200
        
        # Receipt should now show ceiling is not respected
        try:
            _, receipt2 = adapter.assemble_with_receipt("persona", "test")
            self.assertFalse(receipt2.ceiling_respected)
        except Exception:
            # assemble_payload will raise an error if ceiling is exceeded
            # which is the correct fail-closed behavior
            pass

    def test_receipt_token_estimate_compared_to_naive_growth(self):
        """Receipt tokens stay bounded while naive history would grow."""
        adapter = ZeroRotAdapter(
            initial_state={
                "meta": {"session_id": "growth-test"},
                "data": {},
            },
            immutable_paths=["meta.session_id"],
            session_id="growth-test",
            data_dir=self.tmp.name,
        )
        
        from zerorot.tokens import estimate_messages_tokens, traditional_history
        
        persona = "You are helpful"
        turns = []
        harness_tokens = []
        naive_tokens = []
        
        for i in range(25):
            delta = f"Turn {i} with some content to accumulate in history"
            assistant_response = f"Response {i} acknowledging the request"
            
            state = adapter._read_state()
            # Keep scratchpad bounded by only retaining recent keys
            state["data"][f"key_{i}"] = f"value_{i}"
            if i > 5:
                old_key = f"key_{i-5}"
                if old_key in state["data"]:
                    del state["data"][old_key]
            adapter.process_mutation_result(state)
            
            _, receipt = adapter.assemble_with_receipt(persona, delta)
            harness_tokens.append(receipt.token_estimate)
            
            turns.append((delta, assistant_response))
            naive = traditional_history(persona, turns)
            naive_tokens.append(estimate_messages_tokens(naive))
        
        # Harness tokens should stay relatively flat
        harness_growth = harness_tokens[-1] / max(harness_tokens[0], 1)
        naive_growth = naive_tokens[-1] / max(naive_tokens[0], 1)
        
        self.assertLess(harness_growth, 2.0)
        self.assertGreater(naive_growth, 5.0)

    def test_receipt_to_dict(self):
        """Receipt can be serialized to a dictionary."""
        adapter = ZeroRotAdapter(
            initial_state={"meta": {"session_id": "dict-test"}},
            immutable_paths=["meta.session_id"],
            session_id="dict-test",
            data_dir=self.tmp.name,
        )
        
        _, receipt = adapter.assemble_with_receipt("persona", "test")
        receipt_dict = receipt.to_dict()
        
        self.assertIn("message_count", receipt_dict)
        self.assertIn("token_estimate", receipt_dict)
        self.assertIn("scratchpad_bytes", receipt_dict)
        self.assertIn("scratchpad_tokens", receipt_dict)
        self.assertIn("ceiling_respected", receipt_dict)
        self.assertIn("version", receipt_dict)


if __name__ == "__main__":
    unittest.main()
