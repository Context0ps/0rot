# 0(rot)

A pluggable, pure-Python memory sandbox that keeps **conversation history** at a fixed two-message frame. Working memory lives outside the prompt — in a local SQLite database — so token growth is a function of scratchpad size, not of how many turns the agent has already run.

**Use it now** if you already run long tool-using agent loops and you are tired of re-sending every old dump on every new turn. The measured case, and the limits of that claim, are in [Benefit.md](Benefit.md).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python -m unittest discover -s tests -p "test_*.py"
python examples/demo_runner.py
zerorot --interactive
```

---

## What this actually does

Traditional agent loops append every user turn, tool dump, and error to one chat thread. Cost then tracks history length, and retrieval quality often drops as the middle of the prompt fills up ([Lost in the Middle](https://arxiv.org/abs/2307.03172)).

`0(rot)` uses **Hard Erase + Validated Scratchpad (HEVS)**:

1. **Hard erase.** Each assembled payload is exactly two messages: static system instructions and the current delta. Prior chat strings are not stored and not re-injected.
2. **Validated scratchpad.** Durable state is a JSON document in SQLite. Mutations are diffed on dotted paths. Immutable paths are rejected before commit, with a copy of the last valid frame so the model can self-correct.
3. **Append-only audit.** Every init, success, rejection, and rollback is recorded. `rollback(version)` moves the session head to a prior snapshot without deleting later versions.

Token use is **O(1) in conversation turns**. It is **O(scratchpad size)** in the working set. If an agent copies transcripts into the scratchpad, the prompt will grow. That distinction is intentional and tested.

**Scratchpad ceiling.** Optional `max_scratchpad_bytes` and `max_scratchpad_tokens` parameters enforce fail-closed size limits on the scratchpad. Growth via lists, newly added keys, and all other mutations count toward these limits. When a commit or payload assembly would exceed the ceiling, the operation is rejected with a hint to reduce scratchpad size, ensuring the O(1)-history claim holds in practice. The offline recall harness in `tests/test_recall_harness.py` validates that distinctive facts persist across many mutations, the assembled payload remains exactly two messages, and oversized scratchpads are rejected—without calling any vendor model or requiring API keys.

---

## Claims: proven vs disclosed

| Statement | Status |
| --- | --- |
| Assembled payloads are always 2 messages | **Proven** in `tests/test_claims.py` and `tests/test_adapter.py` |
| Prior turn text does not reappear in later payloads | **Proven** |
| Harness token estimates stay bounded while append-only history grows linearly | **Proven** (characters/4 estimator, no vendor tokenizer) |
| Immutable path changes are rejected and audited; state does not advance | **Proven** |
| `rollback(version)` restores the exact prior document | **Proven** |
| PTC child sessions do not inherit parent chat history | **Proven** |
| Broken `[[WikiLinks]]` fail compilation | **Proven** |
| "Cuts API bills by 90%" | **Not measured.** Dollar savings depend on the model, prices, and how large the scratchpad becomes. |
| "Stops attention decay" / lost-in-the-middle | **Cited research, not re-measured here.** The harness avoids long histories; it does not run a vendor eval harness. |

Token estimates in the demo and tests use `len(text) / 4`. They prove **shape** (flat vs linear), not a specific invoice. A local 40-step run on this tree measured harness tokens `221 → 222` (ratio 1.005) against append-only history `44 → 1175` (ratio 26.7).

---

## Local storage

Default data directory: `.zerorot/` (override with `--data-dir` or `ZEROROT_DATA_DIR`).

```
.zerorot/
  zerorot.db                 # source of truth (WAL mode)
  compiled_ontology.json     # optional vault compile output
  sessions/<id>/
    active_scratchpad.json   # inspectable export of the head
    harness_audit.jsonl      # inspectable audit mirror
```

SQLite is local, zero-cloud, and movable. The schema is append-only versions plus a head pointer, so a later backend can replace the file with Postgres without changing the adapter API.

---

## Quick start

```bash
git clone <this-repo>
cd zerorotharness
python3 -m venv .venv && source .venv/bin/activate
chmod +x git_push_init.sh
./git_push_init.sh
pip install -e ".[dev]"
python -m unittest discover -s tests -p "test_*.py"
python examples/demo_runner.py
zerorot --interactive --data-dir .zerorot
```

Useful CLI flags:

```bash
zerorot --show-state --session demo_generic_loop --data-dir /tmp/zerorot_demo
zerorot --audit --session demo_generic_loop --data-dir /tmp/zerorot_demo
zerorot --rollback 1 --session demo_generic_loop --data-dir /tmp/zerorot_demo
zerorot --tool-call '{"meta":{...}}' --session demo_generic_loop --data-dir /tmp/zerorot_demo
```

The demo compiles `examples/demo_vault/`, runs four workload templates (content, devops + nested PTC, support, financial risk), prints a 40-step token curve, and exercises rollback. It leaves a temp directory containing `zerorot.db` so you can inspect it.

For the full “why use this” run — fat tool dumps, window flattening, illegal mutation, and rollback — use the benefit demo. It writes measured JSON you can inspect:

```bash
python examples/benefit_demo.py
# writes examples/benefit_results.json
```

A recorded 50-step run on this tree:

- Last-turn tokens: harness **850** vs append-only **32,981** (38.8x)
- Cumulative tokens if every turn re-sends the whole prompt: **47,207** vs **842,375** (17.8x)
- Messages at turn 50: **2** vs **101**
- After rollback, `WRONG_PATH_FORCE_MIGRATION_OK` is gone from the harness payload and still present in append-only history

---

## Using it as middleware

```python
from core import ZeroRotAdapter, ZeroRotTemplateGenerator

schema, guardrails = ZeroRotTemplateGenerator.generate("devops", "run-1")
adapter = ZeroRotAdapter(
    initial_state=schema,
    immutable_paths=guardrails,
    session_id="run-1",
    data_dir=".zerorot",
    max_scratchpad_bytes=50000,
    max_scratchpad_tokens=12000,
)

payload = adapter.inject_to_raw_payload(
    system_persona=open("ZEROROT_SYSTEM_INSTRUCTION.md").read(),
    user_prompt="Check nginx and record the service status.",
)
# send `payload` to your model — never append prior turns

feedback = adapter.process_mutation(proposed_new_state)
# REJECTED payloads include CURRENT_VALID_STATE for the next attempt

adapter.rollback(1)
```

LangChain / CrewAI tool helpers are optional and degrade to a string if LangChain is not installed.

---

## Uninstall

```bash
pip uninstall zerorotharness -y
rm -rf .zerorot
rm -f .git/hooks/pre-commit
```

---

## License

MIT. See `LICENSE`.
