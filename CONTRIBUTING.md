# Contributing to 0(rot)

Thanks for helping improve 0(rot). This project is a local, pure-Python memory
sandbox that keeps agent conversation history at a fixed two-message frame by
moving working state into a validated SQLite scratchpad. Contributions should
stay auditable and honest about what the evidence supports.

## Development setup

Requires Python 3.10 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python -m unittest discover -s tests -p 'test_*.py'
```

Optional integration extras:

```bash
pip install -e '.[langchain]'
pip install -e '.[claude]'
pip install -e '.[all]'
```

## Tests and quality gates

Before opening a pull request, run:

```bash
python -m unittest discover -s tests -p 'test_*.py'
```

Add a test for any new invariant when you change payload assembly, guardrails,
rollback, ceilings, or integration wrappers. Prefer offline tests that need no
API keys and no live model calls.

## Datasets and secrets

- Never commit datasets, corpora, or large evaluation dumps.
- Never commit `.env` files, API keys, tokens, or credentials.
- Do not run paid live model evaluations in CI. Paid studies need an explicit
  budget cap and stay out of default contributor flows.
- Keep local harness state (`.zerorot/`, `*.db`, scratchpad exports) out of git.

## Translations

README translations live beside the English file as `README.<lang>.md` (for
example `README.zh-CN.md`). Keep claims, commands, flags, numbers, and links as
honest and accurate as the English README, and update translations when the
English front page changes. A language switcher near the top of each README
(`English | 简体中文`, linked) should stay easy to extend for more locales.

## Pull requests

1. Open one focused PR with a clear description of what changed and how you
   tested it.
2. Prefer additive, backward-compatible APIs. Do not silently change library,
   CLI, or integration defaults.
3. Do not rewrite measured demo numbers or fixtures to improve a headline claim.
4. Sign off every commit (Developer Certificate of Origin):

```bash
git commit -s -m "Your message"
```

By using `-s`, you certify the [Developer Certificate of Origin](https://developercertificate.org/).

## Code of conduct

Participation is governed by [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## Security reports

See [SECURITY.md](SECURITY.md). Do not open public issues for vulnerabilities.
