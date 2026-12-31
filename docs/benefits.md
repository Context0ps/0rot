# Why use 0(rot)

Use it if you run **long agent loops** that keep stuffing tool dumps into one
chat thread. That is the case the benefit demo measured.

## What the tool actually does

`0(rot)` is a local memory sandbox, not a hosted agent. On every turn it does
three things the chat window cannot:

1. **Hard erase.** It builds a two-message prompt: system instructions plus this
   turn's delta. Prior chat strings are not stored and not sent again.
2. **Validated scratchpad.** Facts live in SQLite as a JSON document. Mutations
   are dotted-path diffs. Immutable fields are rejected before commit, with the
   last valid frame returned so the model can retry.
3. **Rollback.** Versions are append-only. `rollback(n)` moves the session head
   to a prior snapshot. Later versions stay readable. Chat history cannot rewind.

The model is still your model. This layer decides **what the model is allowed to
see and what state is allowed to change**.

## Why that matters in practice

**You stop re-sending dead context.** The expensive part of an agent loop is
often not the latest instruction — it is the nginx log from turn 3 still sitting
in the turn-50 prompt. The offline demo's last turn was 38.8× smaller in
estimated prompt tokens; cumulative re-send area under the curve was 17.8×
smaller. Those are **prompt-token shape** ratios on a synthetic 50-step loop,
not a measured invoice cut.

**The model sees a working set.** Current host, last error code, and similar
fields live in the scratchpad on purpose.

**A wrong path is recoverable.** Rollback moves the head. The next assembled
prompt does not contain the bad marker.

**Guardrails are local and fail closed.** Illegal immutable mutations do not
write; the harness returns `CURRENT_VALID_STATE`.

## When you should not use it

Skip this harness for a one-shot question with no tools and no state. The
overhead is not worth it.

Isolated sub-agents are real sessions. They do not call a model unless you pass
an `executor`.

Full measurement details and caveats: [whats-measured.md](whats-measured.md).
