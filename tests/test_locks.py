#!/usr/bin/env python3
import os
import tempfile
import threading
import time
import unittest

from zerorot.locks import FileLock


class TestFileLock(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "test.lock")

    def tearDown(self):
        self.tmp.cleanup()

    def test_exclusive_lock_serializes_writers(self):
        order = []

        def worker(name):
            with FileLock(self.path, timeout=2.0):
                order.append(f"{name}-in")
                time.sleep(0.05)
                order.append(f"{name}-out")

        threads = [
            threading.Thread(target=worker, args=("a",)),
            threading.Thread(target=worker, args=("b",)),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(len(order), 4)
        self.assertTrue(order[0].endswith("-in"))
        self.assertTrue(order[1].endswith("-out"))
        self.assertEqual(order[0].split("-")[0], order[1].split("-")[0])

    def test_stale_lock_is_broken(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write("999999")
        past = time.time() - 120
        os.utime(self.path, (past, past))
        with FileLock(self.path, timeout=1.0, stale_after=30.0):
            self.assertTrue(os.path.exists(self.path))
        self.assertFalse(os.path.exists(self.path))


if __name__ == "__main__":
    unittest.main()
