# 0(rot)

**[English](README.md) | [简体中文](README.zh-CN.md)**

<p align="center">
  <img src="docs/assets/logo-0rot-mono-wide.svg" alt="0(rot)" width="520"/>
</p>

[![CI](https://github.com/Context0ps/0rot/actions/workflows/ci.yml/badge.svg)](https://github.com/Context0ps/0rot/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)

**A pure-Python memory sandbox that keeps agent prompts bounded by moving working state out of the transcript into a validated local SQLite scratchpad.**

<!-- DEMO VIDEO: embed here -->

![0(rot) quickstart demo](docs/demo/quickstart.gif)

<sub>No-model quickstart: adapter turns → old transcript dropped → fact from ledger → flat receipts. Re-record with `vhs docs/demo/quickstart.tape`.</sub>

## Why 0(rot)

- 📌 **Fixed two-message frame.** Each assembled payload is system instructions + this turn’s delta — prior chat strings are not re-injected.
- 🗂️ **Validated scratchpad.** Durable JSON state in SQLite with dotted-path diffs and fail-closed immutable paths.
- 🧾 **Per-turn receipts.** Message count, token estimate, scratchpad size, and ceiling status on every assembly.
- 🔄 **Real rollback.** Append-only versions; `rollback(n)` moves the session head without deleting history.
- 📏 **Honest measurement.** Offline demos prove prompt-token *shape* (`characters/4`); they do not claim invoice cuts.

## Quick start (60 seconds)

Requires Python 3.10+. No model calls:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m unittest discover -s tests -p "test_*.py"
python docs/demo/quickstart_demo.py
```

Useful CLI:

```bash
zerorot --show-state --session demo --data-dir .zerorot
zerorot --audit --session demo --data-dir .zerorot
```

## How it works

```text
this turn's delta ──► 2-message payload ──► your model
                         ▲
                         │ scratchpad head + ceilings
                    SQLite ledger (versions + audit)
```

Hard erase keeps conversation history out of the prompt. The scratchpad holds
the working set. Details: [docs/how-it-works.md](docs/how-it-works.md).

## Integrations

Drop-in adapters for **LangChain**, **Claude**, and **Pi** intercept growing
transcripts and expose `query_fact`. See
[docs/integrations.md](docs/integrations.md).

## What's measured

Offline tests and demos prove: payloads stay at **2 messages**, prior turn text
does not return, and harness token estimates stay bounded while append-only
history grows linearly. Tokens use `len(text) / 4` — shape, not a vendor bill.

A recorded 50-step synthetic loop: last-turn harness **850** vs append-only
**32,981** estimated tokens; cumulative re-send area **47,207** vs **842,375**.
Caveats and the full claims table:
[docs/whats-measured.md](docs/whats-measured.md).

## Docs

- [How it works](docs/how-it-works.md) · [What's measured](docs/whats-measured.md) · [Benefits](docs/benefits.md)
- [Integrations](docs/integrations.md) · [Roadmap](docs/roadmap.md) · [Pre-release audit](docs/pre-release-audit.md)
- [Changelog](CHANGELOG.md) · System prompt: [`ZEROROT_SYSTEM_INSTRUCTION.md`](ZEROROT_SYSTEM_INSTRUCTION.md)

## Roadmap

Keep offline claim tests as the default path; harden drop-in interception
ergonomics; expand integration examples; optional tokenizer behind an opt-in
flag. See [docs/roadmap.md](docs/roadmap.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Run
`python -m unittest discover -s tests -p 'test_*.py'`.

## License

Licensed under the [Apache License, Version 2.0](LICENSE). See [NOTICE](NOTICE).
