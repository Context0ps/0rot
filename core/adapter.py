"""Hard Erase + Validated Scratchpad (HEVS) adapter.

Conversation history is never stored or re-injected. Durable memory lives in
SQLite. Optional JSON exports exist only for local inspection.
"""

from __future__ import annotations

import json
import os
import uuid
from typing import Any, Callable, Dict, List, Optional

from core.jsonutil import compute_diff, first_immutable_violation, rejection_hint
from core.models import (
    MutationResult,
    StateConflictError,
    ZeroRotError,
    error_result,
    rejected_result,
    success_result,
)
from core.store import ZeroRotStore
from core.tokens import estimate_messages_tokens, payload_char_count


Executor = Callable[[List[Dict[str, str]]], str]


def default_data_dir() -> str:
    return os.environ.get("ZEROROT_DATA_DIR", os.path.join(os.getcwd(), ".zerorot"))


class ZeroRotAdapter:
    """Universal middleware for O(1)-history agent loops."""

    def __init__(
        self,
        initial_state: Optional[Dict[str, Any]] = None,
        immutable_paths: Optional[List[str]] = None,
        session_id: str = "default",
        data_dir: Optional[str] = None,
        workload_type: Optional[str] = None,
        vault_path: Optional[str] = None,
    ):
        self.session_id = session_id
        self.data_dir = os.path.abspath(data_dir or default_data_dir())
        self.store = ZeroRotStore(self.data_dir)
        self.vault_path = vault_path
        self.immutable_paths = list(immutable_paths or ["meta.session_id"])

        if not self.store.has_session(session_id):
            if initial_state is None:
                initial_state = {
                    "meta": {"session_id": session_id, "step_counter": 1},
                    "runtime_state": {},
                }
            self.store.create_session(
                session_id=session_id,
                initial_state=initial_state,
                immutable_paths=self.immutable_paths,
                workload_type=workload_type,
            )
        else:
            self.immutable_paths = self.store.get_immutable_paths(session_id)

        # Compatibility aliases used by older callers and the CLI.
        session_dir = self.store.session_dir(session_id)
        self.state_file = os.path.join(session_dir, "active_scratchpad.json")
        self.lock_path = os.path.join(session_dir, "active_scratchpad.lock")
        self.audit_log = os.path.join(session_dir, "harness_audit.jsonl")

    def _read_state(self) -> Dict[str, Any]:
        return self.store.get_state(self.session_id)

    def _write_state(self, state: Dict[str, Any]) -> int:
        result = self.process_mutation_result(state)
        if not result.ok:
            raise ZeroRotError(str(result))
        return int(result.version or self.current_version())

    def current_version(self) -> int:
        return self.store.get_version(self.session_id)

    def process_mutation_result(
        self,
        proposed_state: Optional[Dict[str, Any]] = None,
        proposed_new_state: Optional[Dict[str, Any]] = None,
        expected_version: Optional[int] = None,
    ) -> MutationResult:
        payload = proposed_state if proposed_state is not None else proposed_new_state
        if not isinstance(payload, dict):
            return error_result("Proposed state must be a JSON object.", self.session_id)

        try:
            old_state, current_version = self.store.get_state_with_version(self.session_id)
            if expected_version is not None and expected_version != current_version:
                raise StateConflictError(
                    f"Session '{self.session_id}' advanced from version {expected_version} "
                    f"to {current_version}; reload the state and retry."
                )
            immutable_paths = self.store.get_immutable_paths(self.session_id)
            diff = compute_diff(old_state, payload)
            violated = first_immutable_violation(diff, immutable_paths)
            if violated:
                hint = rejection_hint(violated, old_state, immutable_paths)
                message = f"Mutating immutable restriction '{violated}' is forbidden."
                self.store.record_rejection(self.session_id, diff, message)
                return rejected_result(
                    message=message,
                    diff=diff,
                    hint=hint,
                    session_id=self.session_id,
                    version=self.store.get_version(self.session_id),
                )

            version = self.store.commit_state(
                self.session_id,
                payload,
                diff,
                "State modified.",
                expected_version=current_version,
            )
            return success_result(
                message="State modified.",
                diff=diff,
                version=version,
                session_id=self.session_id,
            )
        except StateConflictError as exc:
            return error_result(f"Concurrent update rejected: {exc}", self.session_id)
        except Exception as exc:
            return error_result(f"Processing failed: {exc}", self.session_id)

    def process_mutation(
        self,
        proposed_state: Optional[Dict[str, Any]] = None,
        proposed_new_state: Optional[Dict[str, Any]] = None,
        expected_version: Optional[int] = None,
    ) -> str:
        return str(
            self.process_mutation_result(proposed_state, proposed_new_state, expected_version)
        )

    def assemble_payload(
        self,
        system_persona: str,
        user_prompt: str,
        knowledge_slice: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, str]]:
        payload, _ = self.assemble_payload_with_version(
            system_persona, user_prompt, knowledge_slice
        )
        return payload

    def assemble_payload_with_version(
        self,
        system_persona: str,
        user_prompt: str,
        knowledge_slice: Optional[Dict[str, Any]] = None,
    ) -> tuple[List[Dict[str, str]], int]:
        """Build a two-message hard-erase frame and return its state version."""
        current_state, state_version = self.store.get_state_with_version(self.session_id)
        system = (
            f"{system_persona}\n\nCRITICAL: You are running inside an O(1) stateless "
            "0(rot) sandbox frame. You must explicitly use tools to mutate the "
            "scratchpad JSON parameters. Do not rely on prior chat turns; they "
            "were discarded."
        )
        user_parts = [
            "=== VALIDATED_SCRATCHPAD_STATE ===",
            json.dumps(current_state, ensure_ascii=False, separators=(",", ":")),
            "=== STATE_VERSION ===",
            str(state_version),
        ]
        if knowledge_slice is not None:
            user_parts.extend(
                [
                    "",
                    "=== COMPILED_KNOWLEDGE_BASE ===",
                    json.dumps(knowledge_slice, ensure_ascii=False, separators=(",", ":")),
                ]
            )
        user_parts.extend(["", "=== NEW_DELTA_INPUT ===", user_prompt])
        return [
            {"role": "system", "content": system},
            {"role": "user", "content": "\n".join(user_parts)},
        ], state_version

    def inject_to_raw_payload(self, system_persona: str, user_prompt: str) -> List[Dict[str, str]]:
        return self.assemble_payload(system_persona, user_prompt)

    def inject_with_knowledge_context(
        self,
        system_persona: str,
        user_prompt: str,
        context_seeds: List[str],
    ) -> List[Dict[str, str]]:
        from core.ontology_compiler import ZeroRotOntologyCompiler

        compiler = ZeroRotOntologyCompiler(
            vault_path=self.vault_path or os.path.join(self.data_dir, "knowledge_vault"),
            data_dir=self.data_dir,
        )
        knowledge_slice = compiler.query_context_slice(seed_terms=context_seeds, depth=1)
        return self.assemble_payload(system_persona, user_prompt, knowledge_slice)

    def spawn_stateless_subagent(
        self,
        specific_task: str,
        context_seeds: List[str],
        executor: Optional[Executor] = None,
    ) -> str:
        """Fork an isolated child session. Parent chat history is not copied."""
        from core.ontology_compiler import ZeroRotOntologyCompiler

        child_id = f"{self.session_id}::sub::{uuid.uuid4().hex[:8]}"
        child_state = {
            "meta": {
                "session_id": child_id,
                "parent_session_id": self.session_id,
                "workflow_type": "PTC_SUBAGENT",
                "step_counter": 1,
            },
            "task": {"instruction": specific_task, "seeds": list(context_seeds)},
            "runtime_state": {"execution_status": "ISOLATED"},
        }
        child = ZeroRotAdapter(
            initial_state=child_state,
            immutable_paths=["meta.session_id", "meta.parent_session_id"],
            session_id=child_id,
            data_dir=self.data_dir,
            workload_type="ptc_subagent",
            vault_path=self.vault_path,
        )
        compiler = ZeroRotOntologyCompiler(
            vault_path=self.vault_path or os.path.join(self.data_dir, "knowledge_vault"),
            data_dir=self.data_dir,
        )
        knowledge_slice = compiler.query_context_slice(seed_terms=context_seeds, depth=1)
        payload = child.assemble_payload(
            system_persona="You are an isolated 0(rot) micro-worker. You cannot see parent chat history.",
            user_prompt=specific_task,
            knowledge_slice=knowledge_slice,
        )
        if executor is not None:
            output = executor(payload)
        else:
            output = (
                f"Isolated dry-run completed for '{specific_task}' "
                f"using seeds {context_seeds}."
            )

        result = {
            "child_session_id": child_id,
            "parent_session_id": self.session_id,
            "parent_history_included": False,
            "payload_message_count": len(payload),
            "payload_tokens": estimate_messages_tokens(payload),
            "knowledge_slice_keys": sorted(knowledge_slice.keys()),
            "output": output,
        }
        return json.dumps(result, ensure_ascii=False)

    def rollback(self, to_version: int) -> Dict[str, Any]:
        return self.store.rollback(self.session_id, to_version)

    def audit_log_events(self) -> List[Dict[str, Any]]:
        return self.store.list_audit(self.session_id)

    def payload_metrics(self, system_persona: str, user_prompt: str) -> Dict[str, int]:
        messages = self.assemble_payload(system_persona, user_prompt)
        return {
            "message_count": len(messages),
            "char_count": payload_char_count(messages),
            "token_estimate": estimate_messages_tokens(messages),
            "state_version": self.current_version(),
        }

    def get_langchain_tool(self):
        try:
            from langchain.tools import StructuredTool
            from pydantic import BaseModel, Field

            class ZeroRotSchema(BaseModel):
                proposed_new_state: dict = Field(
                    description="The complete updated JSON state dictionary frame."
                )
                expected_version: Optional[int] = Field(
                    default=None,
                    description=(
                        "The state_version supplied with the prompt. Include it to reject "
                        "a stale update instead of overwriting a newer scratchpad."
                    ),
                )

            def _mutate(proposed_new_state: dict, expected_version: Optional[int] = None) -> str:
                return self.process_mutation(
                    proposed_new_state=proposed_new_state,
                    expected_version=expected_version,
                )

            return StructuredTool.from_function(
                func=_mutate,
                name="ZeroRot_Update_State",
                description="Propose structural mutations to the system runtime scratchpad.",
                args_schema=ZeroRotSchema,
            )
        except ImportError:
            return "LangChain is not installed locally."

    def get_crewai_tool(self):
        return self.get_langchain_tool()


class ZeroRotHEVSEngine:
    """Compatibility wrapper around ZeroRotAdapter for older call sites."""

    def __init__(
        self,
        state_path: str = "active_scratchpad.json",
        lock_path: str = "active_scratchpad.lock",
        session_id: str = "hevs",
        data_dir: Optional[str] = None,
        initial_state: Optional[Dict[str, Any]] = None,
        immutable_paths: Optional[List[str]] = None,
    ):
        resolved_dir = data_dir
        if resolved_dir is None:
            parent = os.path.dirname(os.path.abspath(state_path))
            resolved_dir = parent if parent else default_data_dir()
        self.adapter = ZeroRotAdapter(
            initial_state=initial_state,
            immutable_paths=immutable_paths,
            session_id=session_id,
            data_dir=resolved_dir,
        )
        self.state_path = self.adapter.state_file
        self.lock_path = lock_path or self.adapter.lock_path
        self.audit_log = self.adapter.audit_log

    def hard_erase_and_assemble(self, system_persona: str, delta_input: str) -> List[Dict[str, str]]:
        return self.adapter.assemble_payload(system_persona, delta_input)

    def validate_and_commit(self, proposed_state: Dict[str, Any], immutable_paths: List[str]) -> str:
        if immutable_paths:
            self.adapter.immutable_paths = list(immutable_paths)
            if self.adapter.store.has_session(self.adapter.session_id):
                # Session already carries stored guardrails; honor the caller's list
                # for this commit only by temporarily checking against it.
                old = self.adapter.store.get_state(self.adapter.session_id)
                diff = compute_diff(old, proposed_state)
                violated = first_immutable_violation(diff, immutable_paths)
                if violated:
                    hint = rejection_hint(violated, old, immutable_paths)
                    message = f"Mutation to immutable path '{violated}' was blocked."
                    self.adapter.store.record_rejection(self.adapter.session_id, diff, message)
                    return str(
                        rejected_result(
                            message=message,
                            diff=diff,
                            hint=hint,
                            session_id=self.adapter.session_id,
                            version=self.adapter.current_version(),
                        )
                    )
        return self.adapter.process_mutation(proposed_state)
