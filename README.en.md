# Meta-DGTF · Daosheng Three-Stage Model

[![CI](https://github.com/liao-wc/Meta-DGTF/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/liao-wc/Meta-DGTF/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python 3.13+](https://img.shields.io/badge/Python-3.13%2B-3776AB.svg)](https://www.python.org/)

> **Open source (since 2026-11-28) under Apache-2.0.** Source, docs and acceptance evidence ship with the repository; model weights, runtime memory, credentials and user data do not (see [docs/OPEN_SOURCE.md](docs/OPEN_SOURCE.md)).

A **single-file four-layer spiral reasoning engine** + **V2 tri-planar core** + **local web workbench**:
practice / research / collision / meta — producing auditable, replayable, fusion-ready artifacts.

[简体中文](README.md) | English

## Highlights

- **Four layers**: each layer has its own goal, stop criteria and views; layers can run solo, in parallel, or resume from checkpoints.
- **V2 tri-plane core**: knowledge plane (EML v2), control plane (Scheduler v2), execution-plane contracts.
- **Fact and answer gates**: evidence, citations and answer-readiness are checked separately from process quality.
- **Local-first**: runs against local models (or optional cloud APIs) with a local web workbench.

## Quick start

```bash
git clone https://github.com/liao-wc/Meta-DGTF.git
cd Meta-DGTF
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
./dev.cmd doctor          # Windows; Linux/macOS: python scripts/dev.py doctor
python scripts/start_app.py
```

## One-command development

| Command | What it does |
|---|---|
| `./dev.cmd status` | Branch, ahead/behind, change summary |
| `./dev.cmd check` | Secret scan + version + file integrity |
| `./dev.cmd check --full` | Adds the engine fast gate |
| `./dev.cmd ship -m "feat: ..."` | Check → add → commit -s → push |
| `./dev.cmd sync` | Fetch + rebase + push |
| `./dev.cmd hooks` | Enable the bundled `.githooks/pre-commit` gate |
| `./dev.cmd doctor` | Environment / remote / hook self-check |

On Linux/macOS use `python scripts/dev.py <command>`.

## Repository layout

| Path | Purpose |
|---|---|
| `dgtf_engine/` | Four-layer engine and V2 core |
| `dgtf_app/` | Local web workbench and backend |
| `dgtf_super_agent/` | Scheduling / agent orchestration |
| `dgtf_memory/` | Memory modules (runtime data excluded) |
| `docs/` | Design, evidence and release notes |
| `scripts/` | Gates, checks and developer tooling |
| `.github/` | CI, release, security and templates |

## Open-source scope

Included: source, docs, tests, gates and reproducible evidence.
Not included: model weights, `dgtf_memory/`, logs, credentials, user uploads and large archives.
See [docs/OPEN_SOURCE.md](docs/OPEN_SOURCE.md) for the full boundary.

## Contributing and security

- [CONTRIBUTING.md](CONTRIBUTING.md) · [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- Security issues: use **Security → Report a vulnerability** (see [SECURITY.md](SECURITY.md)).
- Run `python scripts/dev.py check` before opening a pull request.

## License

Apache License 2.0 — see [LICENSE](LICENSE) and [NOTICE](NOTICE).
