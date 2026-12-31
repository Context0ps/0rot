# Changelog

All notable changes to 0(rot) are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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
