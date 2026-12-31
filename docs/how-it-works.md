# How 0(rot) works

Traditional agent loops append every user turn, tool dump, and error to one chat
thread. Cost then tracks history length, and retrieval quality often drops as
the middle of the prompt fills up
([Lost in the Middle](https://arxiv.org/abs/2307.03172)).

`0(rot)` uses **Hard Erase + Validated Scratchpad (HEVS)**:

```text
  ┌──────────────┐     assemble      ┌──────────────────────────┐
  │ this turn's  │ ───────────────▶  │ 2-message payload        │
  │ delta        │                   │  1. system instructions  │
  └──────────────┘                   │  2. current delta + pad  │
                                     └────────────┬─────────────┘
                                                  │
         prior chat strings are NOT re-injected   │
                                                  ▼
                                     ┌──────────────────────────┐
                                     │ SQLite ledger            │
                                     │  scratchpad (JSON head)  │
                                     │  append-only versions    │
                                     │  audit log               │
                                     └──────────────────────────┘
```

1. **Hard erase.** Each assembled payload is exactly two messages: static system
   instructions and the current delta. Prior chat strings are not stored and not
   re-injected.
2. **Validated scratchpad.** Durable state is a JSON document in SQLite.
   Mutations are diffed on dotted paths. Immutable paths are rejected before
   commit, with a copy of the last valid frame so the model can self-correct.
3. **Append-only audit.** Every init, success, rejection, and rollback is
   recorded. `rollback(version)` moves the session head to a prior snapshot
   without deleting later versions.

Token use is **O(1) in conversation turns**. It is **O(scratchpad size)** in the
working set. If an agent copies transcripts into the scratchpad, the prompt will
grow. That distinction is intentional and tested.

**Scratchpad ceiling.** Optional `max_scratchpad_bytes` and
`max_scratchpad_tokens` enforce fail-closed size limits. When a commit or payload
assembly would exceed the ceiling, the operation is rejected with a hint to
reduce scratchpad size.

## Local storage

Default data directory: `.zerorot/` (override with `--data-dir` or
`ZEROROT_DATA_DIR`).

```text
.zerorot/
  zerorot.db                 # source of truth (WAL mode)
  compiled_ontology.json     # optional vault compile output
  sessions/<id>/
    active_scratchpad.json   # inspectable export of the head
    harness_audit.jsonl      # inspectable audit mirror
```

SQLite is local, zero-cloud, and movable. The schema is append-only versions plus
a head pointer.

## Middleware sketch

```python
from zerorot import ZeroRotAdapter, ZeroRotTemplateGenerator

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
adapter.rollback(1)
```

See also [integrations](integrations.md) and [what's measured](whats-measured.md).
