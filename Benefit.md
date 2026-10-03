---
title: Why use 0(rot) right now
date: 2026-10-02
tags:
  - zerorot
  - harness
  - claims
aliases:
  - Benefits
  - Why 0(rot)
---

# Why use 0(rot) right now

Use it if you run **long agent loops** that keep stuffing tool dumps into one chat thread. That is the case the benefit demo measured. Do not use it as a promise that every invoice drops 90%.

## What the tool actually does

`0(rot)` is a local memory harness, not a hosted agent. On every turn it does three things the chat window cannot:

1. **Hard erase.** It builds a two-message prompt: system instructions plus this turn's delta. Prior chat strings are not stored and not sent again.
2. **Validated scratchpad.** Facts live in SQLite as a JSON document. Mutations are dotted-path diffs. Immutable fields (`session_id`, `target_host`, policy flags) are rejected before commit, with the last valid frame returned so the model can retry.
3. **Rollback.** Versions are append-only. `rollback(n)` moves the session head to a prior snapshot. Later versions stay readable. Chat history cannot rewind.

That is the product. The model is still your model. This layer decides **what the model is allowed to see and what state is allowed to change**.

## What the benefit demo proved

`examples/benefit_demo.py` drove the real `ZeroRotAdapter` and SQLite store for 50 staging-deploy turns. Each turn included a fat synthetic tool dump (nginx log, traceback, git diff, or SQL EXPLAIN). No vendor model was called. Tokens are `len(text) / 4`.

| At turn 50 | 0(rot) harness | Append-only chat |
| --- | ---: | ---: |
| Messages in the prompt | 2 | 101 |
| Tokens this turn | 850 | 32,981 |
| Tokens if every turn re-sends the whole prompt | 47,207 | 842,375 |
| Prior dumps still in the prompt | no | yes |
| `WRONG_PATH_FORCE_MIGRATION_OK` after rewind | gone | still there |
| Illegal `target_host` change | rejected | just another chat line |

Harness last-turn size stayed in **835–1,126** tokens. The sawtooth is dump type, not history length. Turn 1 can be slightly *larger* on the harness (1,079 vs 840) because it ships the scratchpad frame. The win starts at turn 2.

Checkpoint was SQLite v10. Steps 11–14 wrote the wrong-path marker. Rollback restored `last_status = HEALTHY` and cleared the note. Append-only history still contained the marker at turn 50.

> [!success] Why you should use it now
> If your agents already loop — deploy, support, audit, ETL — you are already paying for every old log on every new call, and you cannot rewind a bad step without the model still seeing it. This harness stops both of those, locally, with no cloud dependency.

## Why that matters in practice

**You stop re-paying for dead context.** The expensive part of an agent is not the latest instruction. It is the nginx log from turn 3 still sitting in the turn-50 prompt. The demo's last turn was 38.8× smaller. The area under the curve — what you would have billed if each call resends the whole thread — was 17.8× smaller.

**The model sees a working set, not a landfill.** Retrieval does not have to hunt through 101 messages to find the current host or the last error code. Those fields are in the scratchpad on purpose.

**A wrong path is recoverable.** Chat can say "ignore the last four steps." The tokens and the contamination stay. Rollback moves the head. The next assembled prompt does not contain the bad marker.

**Guardrails are local and fail closed.** Changing `target_host` to `0.0.0.0` did not write. The harness returned `CURRENT_VALID_STATE`. That is cheaper and safer than hoping the model obeys a policy paragraph buried in history.

## When you should not use it

> [!warning] Not claimed
> These ratios are this 50-step loop, not a 90% invoice cut and not a measured fix for lost-in-the-middle on a vendor model.
>
> If the agent copies transcripts into the scratchpad, the prompt grows with the scratchpad. Dollar cost still depends on the model and the price per token.
>
> Isolated sub-agents are real sessions. They do not call a model unless you pass an `executor`.

Skip this harness for a one-shot question with no tools and no state. The overhead is not worth it.

## Prove it on this tree

```bash
source .venv/bin/activate
python examples/benefit_demo.py
# writes examples/benefit_results.json
```

Related: [[README]] · [[AGENT]] · [[ZEROROT_SYSTEM_INSTRUCTION]]
