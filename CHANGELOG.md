# Changelog

All notable changes to 0(rot) are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.2.0] - 2026-12-30

### Changed

- **Breaking:** renamed the import package from `core` to `zerorot`, and moved
  integrations under `zerorot.integrations` so the project ships one top-level
  package. There is no `core` compatibility shim (that would reintroduce the
  name clash with other packages named `core`).
- **Breaking:** renamed the distribution from `zerorotharness` to `zerorot`
  (PyPI / `pip install` name now matches the import and CLI).
- Console script entry point is now `zerorot = zerorot.cli:main`.
- Package metadata version set to `0.2.0`.

### Migration

```python
# before
from core.adapter import ZeroRotAdapter
from core import ZeroRotAdapter
from integrations import intercept_langchain_messages

# after
from zerorot.adapter import ZeroRotAdapter
from zerorot import ZeroRotAdapter
from zerorot.integrations import intercept_langchain_messages
```

```bash
pip uninstall zerorotharness -y
pip install -e .
# or: pip install zerorot
```

Library, CLI, and integration behavior and defaults are otherwise unchanged.

### Added

- `README.zh-CN.md` (Simplified Chinese) with a language switcher on both
  READMEs, plus a CONTRIBUTING note for keeping `README.<lang>.md` in sync.

## [0.1.0] - 2026-12-30

### Added

- Public early-preview packaging: Apache-2.0 license, `NOTICE`, contributor
  docs (`CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`), issue and PR
  templates, and a GitHub Actions CI workflow for Python 3.10–3.12.
- Short README plus linked docs (`docs/how-it-works.md`, `docs/integrations.md`,
  `docs/whats-measured.md`, `docs/benefits.md`, `docs/roadmap.md`), a
  reproducible terminal demo (`docs/demo/`), and a pre-release audit.
- Brand lockup asset `docs/assets/logo-0rot-mono-wide.svg` (accent `#00e5c0`).

### Changed

- License from MIT to Apache-2.0.
- Package metadata version set to `0.1.0` for the public preview.
- README rewritten as a scannable front page; detailed claims, integrations,
  and measured demos live under `docs/`.

### Notes

- This is an early open-source preview. Library, CLI, and integration defaults
  are unchanged. Proven claims cover prompt shape and offline token estimates
  (`characters/4`), not invoice dollars or vendor attention evals — see
  [docs/whats-measured.md](docs/whats-measured.md).
