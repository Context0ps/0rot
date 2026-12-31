"""Compile a local Markdown vault into a reference-safe ontology graph."""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from zerorot.locks import FileLock


class ZeroRotOntologyCompiler:
    """Turn an Obsidian-style vault into a compiled, link-checked graph."""

    def __init__(
        self,
        vault_path: str = "knowledge_vault",
        data_dir: Optional[str] = None,
        compiled_graph_file: Optional[str] = None,
    ):
        self.vault_path = vault_path
        self.data_dir = os.path.abspath(data_dir or os.getcwd())
        os.makedirs(self.data_dir, exist_ok=True)
        self.compiled_graph_file = compiled_graph_file or os.path.join(
            self.data_dir, "compiled_ontology.json"
        )
        self.lock_path = os.path.join(self.data_dir, "ontology.compile.lock")
        self.nodes: Dict[str, Dict[str, Any]] = {}
        self.edges: Dict[str, Set[str]] = {}

        if not os.path.exists(self.vault_path):
            os.makedirs(self.vault_path, exist_ok=True)

    def parse_obsidian_vault(self) -> int:
        """Scan markdown notes for frontmatter and [[WikiLinks]]."""
        parsed_count = 0
        frontmatter_pattern = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)
        wikilink_pattern = re.compile(r"\[\[([^\]|]+)(?:\|[^\]]+)?\]\]")

        for root, _, files in os.walk(self.vault_path):
            for file in files:
                if not file.endswith(".md"):
                    continue
                term_name = os.path.splitext(file)[0].strip().lower()
                file_path = os.path.join(root, file)
                with open(file_path, "r", encoding="utf-8") as handle:
                    content = handle.read()

                properties: Dict[str, Any] = {
                    "type": "undefined_taxonomy",
                    "version": 1,
                    "description": "",
                }
                frontmatter_match = frontmatter_pattern.match(content)
                if frontmatter_match:
                    raw_yaml = frontmatter_match.group(1)
                    for line in raw_yaml.split("\n"):
                        if ":" in line:
                            key, value = line.split(":", 1)
                            properties[key.strip().lower()] = (
                                value.strip().strip('"').strip("'")
                            )
                    body_content = content[frontmatter_match.end() :]
                else:
                    body_content = content

                associations = []
                for link in wikilink_pattern.findall(body_content):
                    cleaned_link = link.strip().lower()
                    if cleaned_link and cleaned_link != term_name:
                        associations.append(cleaned_link)

                properties["description"] = body_content.strip()[:150]
                self.register_term(term=term_name, properties=properties, associations=associations)
                parsed_count += 1
        return parsed_count

    def register_term(self, term: str, properties: Dict[str, Any], associations: List[str]) -> None:
        term = term.strip().lower()
        processed_associations = [item.strip().lower() for item in associations]
        self.nodes[term] = {"term_name": term, "properties": properties}
        if term not in self.edges:
            self.edges[term] = set()
        for assoc in processed_associations:
            self.edges[term].add(assoc)
            if assoc not in self.edges:
                self.edges[assoc] = set()

    def compile(self) -> Tuple[bool, str]:
        """Compile link pathways. Fail closed on missing wiki targets."""
        compiled_output: Dict[str, Any] = {}
        for node_name, node_data in self.nodes.items():
            valid_links = []
            for target in self.edges.get(node_name, set()):
                if target not in self.nodes:
                    return (
                        False,
                        (
                            "COMPILE ERROR: Broken connection found in your vault. "
                            f"'{node_name}.md' references '[[{target}]]', but "
                            f"'{target}.md' does not exist."
                        ),
                    )
                valid_links.append(target)
            compiled_output[node_name] = {
                "attributes": node_data["properties"],
                "linked_associations": sorted(valid_links),
            }

        parent = os.path.dirname(self.compiled_graph_file)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with FileLock(self.lock_path):
            with open(self.compiled_graph_file, "w", encoding="utf-8") as handle:
                json.dump(compiled_output, handle, indent=2)
                handle.write("\n")
        return True, f"SUCCESS: Ontology compiled safely. Managed nodes: {len(compiled_output)}."

    def query_context_slice(self, seed_terms: List[str], depth: int = 1) -> Dict[str, Any]:
        if not os.path.exists(self.compiled_graph_file):
            return {}
        with FileLock(self.lock_path):
            with open(self.compiled_graph_file, "r", encoding="utf-8") as handle:
                graph = json.load(handle)

        extracted_subgraph: Dict[str, Any] = {}
        queue = [term.strip().lower() for term in seed_terms]
        visited: Set[str] = set()

        for _ in range(depth + 1):
            next_queue: List[str] = []
            while queue:
                current = queue.pop(0)
                if current in graph and current not in visited:
                    visited.add(current)
                    extracted_subgraph[current] = graph[current]
                    next_queue.extend(graph[current].get("linked_associations", []))
            queue = next_queue
        return extracted_subgraph
