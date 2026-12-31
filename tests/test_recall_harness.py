#!/usr/bin/env python3
"""Offline recall harness: test that facts persist across many mutations.

This harness validates the O(1)-history claim by:
1. Planting a distinctive fact in the scratchpad on an early turn.
2. Running many later turns that mutate other state.
3. Asserting the fact is still present at the end.
4. Asserting the assembled payload is still exactly two messages.
5. Asserting a deliberately oversized scratchpad is rejected.

No vendor model, no API keys, no LongMemEval wiring.
"""

from __future__ import annotations

import json
import tempfile
import unittest

from zerorot.adapter import ZeroRotAdapter
from zerorot.models import ZeroRotError


class TestScratchpadCeiling(unittest.TestCase):
    """Test that scratchpad size limits are enforced."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_ceiling_bytes_blocks_oversized_commit(self):
        """A commit that exceeds max_scratchpad_bytes is rejected."""
        adapter = ZeroRotAdapter(
            initial_state={"meta": {"session_id": "ceiling-test"}, "data": "small"},
            immutable_paths=["meta.session_id"],
            session_id="ceiling-test",
            data_dir=self.tmp.name,
            max_scratchpad_bytes=200,
        )
        
        # Initial state is under the limit
        result = adapter.process_mutation_result(
            {"meta": {"session_id": "ceiling-test"}, "data": "still small"}
        )
        self.assertTrue(result.ok)
        
        # Try to commit a large state that exceeds the byte limit
        large_state = {
            "meta": {"session_id": "ceiling-test"},
            "data": "x" * 500,
        }
        result = adapter.process_mutation_result(large_state)
        self.assertFalse(result.ok)
        self.assertEqual(result.status, "CEILING_EXCEEDED")
        self.assertIn("bytes exceeds limit", result.message)
        self.assertIn("CURRENT_VALID_STATE", str(result))
        
        # State should not have advanced
        current = adapter._read_state()
        self.assertEqual(current["data"], "still small")

    def test_ceiling_tokens_blocks_oversized_commit(self):
        """A commit that exceeds max_scratchpad_tokens is rejected."""
        adapter = ZeroRotAdapter(
            initial_state={"meta": {"session_id": "token-test"}, "counter": 1},
            immutable_paths=["meta.session_id"],
            session_id="token-test",
            data_dir=self.tmp.name,
            max_scratchpad_tokens=50,
        )
        
        # Try to commit a state that exceeds the token limit
        large_state = {
            "meta": {"session_id": "token-test"},
            "counter": 1,
            "content": "word " * 100,
        }
        result = adapter.process_mutation_result(large_state)
        self.assertFalse(result.ok)
        self.assertEqual(result.status, "CEILING_EXCEEDED")
        self.assertIn("tokens exceeds limit", result.message)

    def test_ceiling_blocks_assemble_payload_when_exceeded(self):
        """assemble_payload raises ZeroRotError if scratchpad exceeds ceiling."""
        adapter = ZeroRotAdapter(
            initial_state={"meta": {"session_id": "assemble-test"}, "data": "small"},
            immutable_paths=["meta.session_id"],
            session_id="assemble-test",
            data_dir=self.tmp.name,
            max_scratchpad_bytes=100,
        )
        
        # Force the state to exceed the ceiling by bypassing checks temporarily
        adapter.max_scratchpad_bytes = None
        large_state = {
            "meta": {"session_id": "assemble-test"},
            "data": "x" * 500,
        }
        adapter.process_mutation_result(large_state)
        
        # Now re-enable the ceiling
        adapter.max_scratchpad_bytes = 100
        
        # Attempting to assemble should raise an error
        with self.assertRaises(ZeroRotError) as ctx:
            adapter.assemble_payload("persona", "test")
        self.assertIn("Cannot assemble payload", str(ctx.exception))
        self.assertIn("bytes exceeds limit", str(ctx.exception))

    def test_growing_lists_count_toward_ceiling(self):
        """Lists that grow should count toward the scratchpad size limit."""
        adapter = ZeroRotAdapter(
            initial_state={
                "meta": {"session_id": "list-test"},
                "items": [],
            },
            immutable_paths=["meta.session_id"],
            session_id="list-test",
            data_dir=self.tmp.name,
            max_scratchpad_bytes=300,
        )
        
        # Add items until we exceed the ceiling
        for i in range(50):
            state = adapter._read_state()
            state["items"].append(f"item_{i}")
            result = adapter.process_mutation_result(state)
            if not result.ok:
                self.assertEqual(result.status, "CEILING_EXCEEDED")
                break
        else:
            self.fail("Expected ceiling to be exceeded by growing list")

    def test_new_keys_count_toward_ceiling(self):
        """Newly added keys should count toward the scratchpad size limit."""
        adapter = ZeroRotAdapter(
            initial_state={"meta": {"session_id": "keys-test"}},
            immutable_paths=["meta.session_id"],
            session_id="keys-test",
            data_dir=self.tmp.name,
            max_scratchpad_bytes=400,
        )
        
        # Add many new keys until we exceed the ceiling
        for i in range(100):
            state = adapter._read_state()
            state[f"key_{i}"] = f"value_{i}_with_some_content"
            result = adapter.process_mutation_result(state)
            if not result.ok:
                self.assertEqual(result.status, "CEILING_EXCEEDED")
                break
        else:
            self.fail("Expected ceiling to be exceeded by new keys")

    def test_no_ceiling_allows_unlimited_growth(self):
        """When no ceiling is configured, growth is not blocked."""
        adapter = ZeroRotAdapter(
            initial_state={"meta": {"session_id": "no-limit"}},
            immutable_paths=["meta.session_id"],
            session_id="no-limit",
            data_dir=self.tmp.name,
        )
        
        # Should be able to commit a large state
        large_state = {
            "meta": {"session_id": "no-limit"},
            "data": "x" * 10000,
        }
        result = adapter.process_mutation_result(large_state)
        self.assertTrue(result.ok)


class TestOfflineRecallHarness(unittest.TestCase):
    """Test that facts persist across many mutations without a model."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_distinctive_fact_persists_across_many_mutations(self):
        """Plant a fact early, mutate many times, assert it's still present."""
        distinctive_fact = "RECALL_ANCHOR_2026_10_03_MUST_PERSIST"
        
        adapter = ZeroRotAdapter(
            initial_state={
                "meta": {"session_id": "recall-test"},
                "anchor": distinctive_fact,
                "counter": 0,
                "runtime": {},
            },
            immutable_paths=["meta.session_id", "anchor"],
            session_id="recall-test",
            data_dir=self.tmp.name,
        )
        
        # Run many mutations that change other parts of the state
        num_mutations = 50
        for i in range(num_mutations):
            state = adapter._read_state()
            state["counter"] = i + 1
            state["runtime"][f"step_{i}"] = f"data_at_turn_{i}"
            
            # Every few turns, delete old runtime keys to simulate churn
            if i > 10 and i % 5 == 0:
                old_keys = [k for k in state["runtime"].keys() if int(k.split("_")[1]) < i - 5]
                for k in old_keys[:3]:
                    del state["runtime"][k]
            
            result = adapter.process_mutation_result(state)
            self.assertTrue(result.ok, f"Mutation {i} failed: {result}")
        
        # Assert the distinctive fact is still present
        final_state = adapter._read_state()
        self.assertEqual(final_state["anchor"], distinctive_fact)
        self.assertEqual(final_state["counter"], num_mutations)
        
        # Assert payload is still exactly 2 messages
        payload = adapter.assemble_payload("persona", "final check")
        self.assertEqual(len(payload), 2)
        
        # Assert the fact appears in the payload
        payload_text = "\n".join(m["content"] for m in payload)
        self.assertIn(distinctive_fact, payload_text)

    def test_recall_with_list_mutations(self):
        """Facts persist even when lists grow and shrink."""
        anchor = "IMMUTABLE_ANCHOR_FACT"
        
        adapter = ZeroRotAdapter(
            initial_state={
                "meta": {"session_id": "list-recall"},
                "anchor": anchor,
                "items": [],
            },
            immutable_paths=["meta.session_id", "anchor"],
            session_id="list-recall",
            data_dir=self.tmp.name,
        )
        
        # Grow and shrink the list many times
        for i in range(30):
            state = adapter._read_state()
            if i % 3 == 0:
                # Grow the list
                state["items"].append(f"item_{i}")
            elif i % 3 == 1 and state["items"]:
                # Shrink the list
                state["items"] = state["items"][:-1]
            else:
                # Replace items
                state["items"] = [f"new_item_{i}"]
            
            result = adapter.process_mutation_result(state)
            self.assertTrue(result.ok)
        
        # Anchor should still be present
        final_state = adapter._read_state()
        self.assertEqual(final_state["anchor"], anchor)

    def test_recall_with_nested_structure_mutations(self):
        """Facts persist even when nested structures are heavily modified."""
        anchor = "NESTED_ANCHOR_CONSTANT"
        
        adapter = ZeroRotAdapter(
            initial_state={
                "meta": {"session_id": "nested-recall"},
                "anchor": anchor,
                "nested": {"level1": {"level2": {}}},
            },
            immutable_paths=["meta.session_id", "anchor"],
            session_id="nested-recall",
            data_dir=self.tmp.name,
        )
        
        # Mutate nested structures many times
        for i in range(40):
            state = adapter._read_state()
            state["nested"]["level1"][f"key_{i}"] = f"value_{i}"
            if i > 5:
                # Delete old keys
                old_key = f"key_{i-5}"
                if old_key in state["nested"]["level1"]:
                    del state["nested"]["level1"][old_key]
            
            result = adapter.process_mutation_result(state)
            self.assertTrue(result.ok)
        
        # Anchor should still be present
        final_state = adapter._read_state()
        self.assertEqual(final_state["anchor"], anchor)
        
        # Payload should still be 2 messages
        payload = adapter.assemble_payload("persona", "nested check")
        self.assertEqual(len(payload), 2)

    def test_recall_combined_with_ceiling(self):
        """Facts persist across mutations when ceiling is enforced."""
        anchor = "CEILING_BOUNDED_ANCHOR"
        
        adapter = ZeroRotAdapter(
            initial_state={
                "meta": {"session_id": "ceiling-recall"},
                "anchor": anchor,
                "data": "",
            },
            immutable_paths=["meta.session_id", "anchor"],
            session_id="ceiling-recall",
            data_dir=self.tmp.name,
            max_scratchpad_bytes=500,
        )
        
        # Mutate until we approach the ceiling
        for i in range(20):
            state = adapter._read_state()
            state["data"] = f"content_{i}" + ("x" * min(i * 2, 50))
            result = adapter.process_mutation_result(state)
            if not result.ok:
                # Hit the ceiling, stop
                break
            self.assertTrue(result.ok)
        
        # Anchor should still be present in the last successful state
        final_state = adapter._read_state()
        self.assertEqual(final_state["anchor"], anchor)


if __name__ == "__main__":
    unittest.main()
