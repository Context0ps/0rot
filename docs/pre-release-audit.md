# Pre-release audit (v0.1.0 public preview)

Date: 2026-12-31  
Scope: readiness assessment for making `Context0ps/0rot` public as an early
open-source preview, plus a full-history hygiene scan of all known branches.  
Tools: `gitleaks` v8.21.2, `trufflehog` v3.88.14, targeted `git grep` /
`git log` for keys, `.env`, dataset filenames, `/Users/` paths, and large
blobs. Fresh venv test runs on Python 3.10–3.12. **No history rewrite,
visibility change, tag, or release was performed.**

## Verdict

**Ready with fixes** — the library works, the offline test suite is green
(82 tests on 3.10 / 3.11 / 3.12), demos run without API keys, and packaging
exposes a working `zerorot` entry point. The preview PR applies the packaging,
license, CI, community, README, and claim-hygiene fixes required before a
private→public flip. Remaining non-blocking notes are listed under
“Needed code changes (not made)” and history hygiene.

## What the repo does

0(rot) is a pure-Python **Hard Erase + Validated Scratchpad (HEVS)** memory
sandbox. Each assembled model payload is exactly two messages; durable working
state lives in a local SQLite ledger with dotted-path guardrails, optional
scratchpad ceilings, append-only versions, rollback, per-turn receipts, and
thin LangChain / Claude / Pi adapters. No cloud runtime is required.

## README vs code

| Area | Status |
| --- | --- |
| Two-message hard erase | Matches `ZeroRotAdapter.assemble_payload` / product-layer tests |
| SQLite scratchpad + rollback | Matches `core/store.py` and claim tests |
| Drop-in `from_traditional_history`, `query_fact`, receipts | Present in `core/adapter.py` and `tests/test_product_layer.py` |
| Integrations | Present under `integrations/`; offline-tested |
| “Cuts API bills by 90%” / “stops attention decay” | **Not measured** as dollar or vendor-attention claims; offline demos measure **prompt-token shape** (`characters/4`). GitHub repo description still carried the old slogans (owner updates description separately). Preview README removes them. |
| Install / quickstart | `pip install -e ".[dev]"`, unittest discovery, `examples/demo_runner.py`, and `zerorot --help` work on a fresh venv |

## Test results (fresh venvs)

| Python | Platform | Result |
| --- | --- | --- |
| 3.10.22 | linux | **82 passed** |
| 3.11.18 | linux | **82 passed** |
| 3.12.16 | linux | **82 passed** |

Command: `pip install -e ".[dev]" && python -m unittest discover -s tests -p 'test_*.py'`.

Also verified offline: `examples/demo_runner.py`, `examples/benefit_demo.py`.

## Packaging

- Distribution name: `zerorotharness` (import path remains `core` / `integrations`)
- Console script: `zerorot = core.cli:main`
- Preview metadata: version `0.1.0`, `requires-python >=3.10`, Apache-2.0
- Optional extras: `dev`, `langchain`, `claude`, `pi`, `all`

## Half-finished / hygiene notes addressed in the preview PR

- License flipped MIT → Apache-2.0 with `NOTICE` (GitHub previously labeled MIT;
  preview standardizes on Apache-2.0)
- CI expanded to Python 3.10–3.12 matrix job names
  `Python X.Y / ubuntu-latest`
- Community files, changelog, short README, docs split, demo GIF
- `.gitignore` covers `.env`, datasets, and reports
- Author metadata no longer points at a placeholder `zerorotharness.org` mailbox

## Full-history audit (report only)

| Finding | Severity | Commit / notes |
| --- | --- | --- |
| No API keys, tokens, PEM blocks, or `.env` contents (gitleaks + trufflehog clean on working tree and git) | none | All scanned refs; trufflehog 0 verified / 0 unverified |
| No `/Users/…` absolute personal paths in tracked blobs | none | Targeted `git grep` across `git rev-list --all` |
| No third-party datasets or blobs >100 KB | none | Largest tracked blob ~25 KB (`examples/benefit_results.json`) |
| Maintainer email `juan.cubeddu@gmail.com` in commit metadata | low | Expected identified maintainer; optional mailmap only if privacy is a concern |
| Author aliases `cubeddu` / `Juan Cubeddu` / `Cursor Agent` | info | Normal for private development history |
| Synthetic benefit demo JSON committed | info | Offline measurement fixture, not a corpus — OK to keep |
| GitHub repo description still markets “cuts API bills by 90%” / “stops attention decay” | medium (metadata) | Not in git; owner should update the GitHub description at publish time (suggested text in the PR report) |
| Package import path remains `core` | info | Intentional; renaming would be a breaking library change — deferred |

Branches examined: `main`, `updates` (`4730ed85…`),
`cursor/scratchpad-ceiling-and-recall-5fa4`.

## Needed code changes (not made)

These would improve the product but are out of scope for a docs/license/CI
preview PR:

1. Public package / import rename away from bare `core` (breaking).
2. Richer non-interactive CLI for remember/recall/receipt printing (demo helper
   lives under `docs/demo/` instead).
3. Optional vendor tokenizer behind an opt-in flag (default estimator stays).
4. Replace placeholder-era branding in ASCII CLI banner beyond the version bump.
5. Decide whether `examples/benefit_results.json` should be generated-only
   (currently committed as a reproducible offline record).

## Recommendation for going public

1. Merge this preview PR.
2. Update the GitHub repository description (and topics) to the honest one-liner.
3. Flip visibility when ready; do **not** rewrite history — there is nothing
   secret-bearing that requires a squash mirror.
4. Tag `v0.1.0` only after the owner explicitly chooses to release.
