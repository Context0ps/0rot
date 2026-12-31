# AGENT.md — 0(rot) harness

This file is the working contract for agents that modify this repository.
The product is a **local HEVS memory sandbox**: hard-erase chat frames plus a
validated SQLite scratchpad. It is not a hosted agent platform.

## What must remain true

1. **Hard erase.** `ZeroRotAdapter.assemble_payload` / `inject_to_raw_payload`
   take no conversation history and return exactly two messages. Prior deltas
   must not reappear in later payloads.
2. **SQLite is source of truth.** JSON scratchpad and JSONL audit files are
   exports. Do not reintroduce CWD-global `active_scratchpad.json` as the live
   store. Sessions stay isolated under `data_dir`.
3. **Guardrails fail closed.** Immutable dotted paths that change or disappear
   are `REJECTED`, audited, and must include a `CURRENT_VALID_STATE` hint.
   `_write_state` may not bypass `process_mutation_result`.
4. **Rollback is real.** Versions are append-only. `rollback(n)` moves the
   session head; later versions stay readable.
5. **Claims stay honest.** Tests in `tests/test_claims.py` prove payload shape
   and isolation. Do not restore unverified billing or attention-accuracy
   slogans without a measurement.

## Layout

```
zerorot/
  adapter.py              # HEVS adapter, PTC spawn, LangChain helper
  store.py                # SQLite sessions, versions, audit, export
  locks.py                # O_EXCL file lock for JSON artifacts
  jsonutil.py             # flatten, diff, LLM JSON extraction
  models.py               # MutationResult
  tokens.py               # offline token estimates
  ontology_compiler.py    # vault compile + context slice
  templates.py            # workload blueprints
  cli.py                  # zerorot entry point
  integrations/           # LangChain, Claude, Pi drop-ins
examples/demo_runner.py     # four profiles + token curve + rollback
examples/benefit_demo.py    # 50-step flattening + rollback, writes benefit_results.json
docs/benefits.md            # why use it now
docs/whats-measured.md      # proven vs not measured
docs/how-it-works.md        # HEVS overview
tests/test_claims.py        # advertised behavior lock
tests/test_benefit_demo.py  # measured flattening and rewind
ZEROROT_SYSTEM_INSTRUCTION.md
```

## How to test

```bash
pip install -e ".[dev]"
python -m unittest discover -s tests -p "test_*.py"
python examples/demo_runner.py
```

Pre-commit (`setup_hooks.py`) runs the same unittest discovery.

## Production hardening already required

- Atomic lock creation (`O_CREAT|O_EXCL`) plus SQLite `BEGIN IMMEDIATE`.
- CLI / tool-call JSON extracted from markdown fences and surrounding prose.
- Rejection responses must be machine-usable (hint + last valid frame).
- PTC `spawn_stateless_subagent` creates a child session and a 2-message
  payload. Dry-run is the default; pass `executor` to call a real model.

## Out of scope unless explicitly requested

Vendor model evals, dollar-cost benchmarks, and hosted databases.
