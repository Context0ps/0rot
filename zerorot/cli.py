"""Interactive and scripted controller for the local 0(rot) harness."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Optional

from zerorot.adapter import ZeroRotAdapter, default_data_dir
from zerorot.jsonutil import parse_llm_json
from zerorot.templates import ZeroRotTemplateGenerator


class ZeroRotCLI:
    def __init__(
        self,
        session_id: str = "zerorot_cli_session",
        data_dir: Optional[str] = None,
        workload_type: str = "generic_loop",
    ):
        blueprint, guardrails = ZeroRotTemplateGenerator.generate(workload_type, session_id)
        self.engine = ZeroRotAdapter(
            initial_state=blueprint,
            immutable_paths=guardrails,
            session_id=session_id,
            data_dir=data_dir or default_data_dir(),
            workload_type=workload_type,
        )

    def print_banner(self) -> None:
        print("=" * 65)
        print(r"   _____             _   )               ")
        print(r"  /  _  \           | | (    _           ")
        print(r"  | | | | (  _  __  | |  _  | | _    __  ")
        print(r"  | | | |  |  _ _ \ | |/ _ \ |  _ \ /  _ ")
        print(r"  | |_| |  | | | | || || (_) | | | || (_ ")
        print(r"  \_____/  |_| |_| ||_(_)___/|_| |_|\___ ")
        print("=" * 65)
        from zerorot import __version__

        print(f"  0(rot) HARNESS v{__version__} — Local stateless memory layer")
        print("  History is erased each turn. State lives in SQLite.")
        print("=" * 65)

    def handle_tool_invocation(self, json_payload_str: str) -> str:
        try:
            proposed_state = parse_llm_json(json_payload_str)
            return self.engine.process_mutation(proposed_state)
        except Exception as exc:
            return f"ERROR: Invalid input formatting or mutation failed: {exc}"

    def show_state(self) -> str:
        return json.dumps(self.engine._read_state(), indent=2)

    def rollback(self, version: int) -> str:
        state = self.engine.rollback(version)
        return (
            f"SUCCESS: Rolled back to version {version}.\n"
            f"{json.dumps(state, indent=2)}"
        )

    def run_interactive_demo(self) -> None:
        self.print_banner()
        while True:
            current_state = self.engine._read_state()
            step = current_state.get("meta", {}).get("step_counter", 1)
            version = self.engine.current_version()
            print(f"\n[Turn Index: {step} | SQLite version: {version}]")
            print("1. View Current Scratchpad State")
            print("2. Propose State Mutation (Simulate Agent Tool Output)")
            print("3. View Audit Log")
            print("4. Rollback To Version")
            print("5. Exit Framework Loop")
            choice = input("Select operation: ").strip()

            if choice == "1":
                print(self.show_state())
            elif choice == "2":
                print(
                    "\nPaste proposed new JSON frame state "
                    "(Press Enter then Ctrl-D or Ctrl-Z to submit):"
                )
                lines = sys.stdin.read()
                if not lines.strip():
                    continue
                print("\nExecuting local validation check...")
                print(f"\nHarness Feedback:\n{self.handle_tool_invocation(lines)}")
            elif choice == "3":
                print(json.dumps(self.engine.audit_log_events(), indent=2))
            elif choice == "4":
                raw = input("Version number: ").strip()
                try:
                    print(self.rollback(int(raw)))
                except Exception as exc:
                    print(f"ERROR: Rollback failed: {exc}")
            elif choice == "5" or choice.lower() == "exit":
                print("Shutting down harness loop.")
                break


def main() -> None:
    parser = argparse.ArgumentParser(description="0(rot) Local Stateless Context Engine")
    parser.add_argument("--interactive", action="store_true", help="Run interactive console loop")
    parser.add_argument("--tool-call", type=str, help="Pass raw JSON state update directly")
    parser.add_argument("--show-state", action="store_true", help="Print the current scratchpad")
    parser.add_argument("--audit", action="store_true", help="Print the append-only audit log")
    parser.add_argument("--rollback", type=int, help="Rewind the session head to a prior version")
    parser.add_argument("--session", default="zerorot_cli_session", help="Session identifier")
    parser.add_argument("--data-dir", default=None, help="Local SQLite/export directory")
    parser.add_argument("--workload", default="generic_loop", help="Template blueprint name")
    args = parser.parse_args()

    cli = ZeroRotCLI(
        session_id=args.session,
        data_dir=args.data_dir,
        workload_type=args.workload,
    )

    if args.interactive:
        cli.run_interactive_demo()
    elif args.tool_call:
        print(cli.handle_tool_invocation(args.tool_call))
    elif args.rollback is not None:
        print(cli.rollback(args.rollback))
    elif args.show_state:
        print(cli.show_state())
    elif args.audit:
        print(json.dumps(cli.engine.audit_log_events(), indent=2))
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
