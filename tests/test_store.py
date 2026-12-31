#!/usr/bin/env python3
import tempfile
import threading
import unittest

from zerorot.models import SessionNotFoundError
from zerorot.store import ZeroRotStore


class TestZeroRotStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = ZeroRotStore(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_create_and_read_session(self):
        self.store.create_session("s1", {"meta": {"n": 1}}, ["meta.n"], "generic")
        self.assertEqual(self.store.get_state("s1"), {"meta": {"n": 1}})
        self.assertEqual(self.store.get_version("s1"), 1)
        self.assertEqual(self.store.get_immutable_paths("s1"), ["meta.n"])

    def test_commit_increments_version_and_keeps_history(self):
        self.store.create_session("s1", {"v": 1}, [])
        self.store.commit_state("s1", {"v": 2}, {"changed": {"v": {"from": 1, "to": 2}}}, "ok")
        self.assertEqual(self.store.get_version("s1"), 2)
        self.assertEqual(self.store.get_state_at("s1", 1), {"v": 1})
        self.assertEqual(self.store.get_state("s1"), {"v": 2})

    def test_rollback_moves_head_without_deleting_versions(self):
        self.store.create_session("s1", {"v": 1}, [])
        self.store.commit_state("s1", {"v": 2}, {"changed": {}, "added": {}, "removed": {}}, "ok")
        restored = self.store.rollback("s1", 1)
        self.assertEqual(restored, {"v": 1})
        self.assertEqual(self.store.get_version("s1"), 1)
        self.assertEqual(self.store.get_state_at("s1", 2), {"v": 2})
        statuses = [event["status"] for event in self.store.list_audit("s1")]
        self.assertIn("ROLLBACK", statuses)

    def test_rollback_then_commit_creates_new_tip(self):
        self.store.create_session("s1", {"v": 1}, [])
        self.store.commit_state("s1", {"v": 2}, {"changed": {}, "added": {}, "removed": {}}, "ok")
        self.store.rollback("s1", 1)
        self.store.commit_state("s1", {"v": 3}, {"changed": {}, "added": {}, "removed": {}}, "ok")
        self.assertEqual(self.store.get_version("s1"), 3)
        self.assertEqual(self.store.get_state("s1"), {"v": 3})

    def test_rejection_is_audited_without_changing_head(self):
        self.store.create_session("s1", {"v": 1}, [])
        self.store.record_rejection("s1", {"changed": {"v": {"from": 1, "to": 9}}}, "blocked")
        self.assertEqual(self.store.get_version("s1"), 1)
        self.assertEqual(self.store.get_state("s1"), {"v": 1})
        self.assertEqual(self.store.list_audit("s1")[-1]["status"], "REJECTED")

    def test_unknown_session_raises(self):
        with self.assertRaises(SessionNotFoundError):
            self.store.get_state("missing")

    def test_export_mirrors_are_written(self):
        self.store.create_session("s1", {"ok": True}, [])
        session_dir = self.store.session_dir("s1")
        self.assertTrue(self.store.has_session("s1"))
        with open(f"{session_dir}/active_scratchpad.json", encoding="utf-8") as handle:
            self.assertIn("ok", handle.read())
        with open(f"{session_dir}/harness_audit.jsonl", encoding="utf-8") as handle:
            self.assertGreater(len(handle.read().strip().splitlines()), 0)

    def test_parallel_sessions_do_not_clobber(self):
        errors = []

        def writer(session_id, value):
            try:
                self.store.create_session(session_id, {"n": value}, [])
                self.store.commit_state(
                    session_id, {"n": value + 1}, {"changed": {}, "added": {}, "removed": {}}, "ok"
                )
            except Exception as exc:
                errors.append(exc)

        threads = [
            threading.Thread(target=writer, args=("alpha", 10)),
            threading.Thread(target=writer, args=("beta", 20)),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, [])
        self.assertEqual(self.store.get_state("alpha"), {"n": 11})
        self.assertEqual(self.store.get_state("beta"), {"n": 21})


if __name__ == "__main__":
    unittest.main()
