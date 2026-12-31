#!/usr/bin/env python3
import os
import tempfile
import unittest

from zerorot.ontology_compiler import ZeroRotOntologyCompiler


class TestZeroRotOntology(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.test_vault = os.path.join(self.tmp.name, "vault")
        os.makedirs(self.test_vault)
        self.compiler = ZeroRotOntologyCompiler(
            vault_path=self.test_vault,
            data_dir=self.tmp.name,
        )

    def tearDown(self):
        self.tmp.cleanup()

    def _write(self, name: str, body: str) -> None:
        with open(os.path.join(self.test_vault, name), "w", encoding="utf-8") as handle:
            handle.write(body)

    def test_broken_link_compilation_failure(self):
        self._write("Agent.md", "---\ntype: test\n---\nReferences a [[MissingLink]].")
        self.compiler.parse_obsidian_vault()
        success, message = self.compiler.compile()
        self.assertFalse(success)
        self.assertIn("COMPILE ERROR", message)
        self.assertFalse(os.path.exists(self.compiler.compiled_graph_file))

    def test_successful_compilation(self):
        self._write("Alpha.md", "Links to [[Beta]].")
        self._write("Beta.md", "Valid node entry.")
        self.assertEqual(self.compiler.parse_obsidian_vault(), 2)
        success, message = self.compiler.compile()
        self.assertTrue(success)
        self.assertIn("SUCCESS", message)
        slice_ = self.compiler.query_context_slice(["alpha"], depth=1)
        self.assertIn("alpha", slice_)
        self.assertIn("beta", slice_)

    def test_self_links_are_ignored(self):
        self._write("Loop.md", "This notes talks about [[Loop]] and [[Other]].")
        self._write("Other.md", "Leaf.")
        self.compiler.parse_obsidian_vault()
        success, message = self.compiler.compile()
        self.assertTrue(success, message)
        slice_ = self.compiler.query_context_slice(["loop"], depth=1)
        self.assertNotIn("loop", slice_["loop"]["linked_associations"])
        self.assertIn("other", slice_["loop"]["linked_associations"])

    def test_frontmatter_and_aliased_wikilink(self):
        self._write(
            "Term.md",
            "---\ntype: policy\nowner: risk\n---\nSee [[Other|display name]].\n",
        )
        self._write("Other.md", "---\ntype: entity\n---\nBody")
        self.compiler.parse_obsidian_vault()
        success, _ = self.compiler.compile()
        self.assertTrue(success)
        slice_ = self.compiler.query_context_slice(["term"], depth=0)
        self.assertEqual(slice_["term"]["attributes"]["type"], "policy")
        self.assertEqual(slice_["term"]["attributes"]["owner"], "risk")

    def test_query_without_compile_returns_empty(self):
        self.assertEqual(self.compiler.query_context_slice(["alpha"]), {})


if __name__ == "__main__":
    unittest.main()
