# Contributing to Bobine

Bobine runs unattended in gyms and studios: a regression stops a class. Issues and pull requests may be written in English or French. [Version française](fr/CONTRIBUTING.md). Participation follows [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Security reports follow [SECURITY.md](SECURITY.md).

## Scope and discipline

Open an issue first for anything beyond a small fix (feature, behavior change, refactoring, new dependency). One logical change per pull request; never mix a fix with a refactoring.

Keep the single-process, offline-first architecture (FastAPI and SQLite); no cloud service or background daemon without prior agreement.

Fix root causes, not symptoms: no silent `try`/`except`, retries, sleeps or workarounds masking a failure.

You answer for every line you submit: understand it, run it, verify that its license allows distribution under MIT, and submit no unreviewed or bulk automated changes.

Target profiles are Android and Android TV (ARM), Linux desktop, Windows and macOS; state explicitly what you tested and what you did not.

Schema changes go through idempotent migrations in `backend/app/database/` with tests on existing data. Bug fixes include a regression test that fails without the fix; new behavior tests normal and failure paths.

## Checks

Run the checks for every component you touch before opening a pull request. CI enforces the same ones; a pull request merges only when the required check `ci-ok` passes.

Backend (Python 3.11-3.13, requires `ffmpeg`, `pytest`, `httpx`):

```bash
ruff check .
python -m compileall -q backend/app scripts
PYTHONPATH=backend python -m pytest backend/tests -q
```

Frontend (Node 22, in `frontend/`):

```bash
npm ci && npm test && npx tsc --noEmit && npm run lint && npm run build
```

Rust (in `native/`, for the whole workspace):

```bash
cargo clippy --locked --all-targets -- -D warnings
cargo test --locked
```

Formatting of the whole workspace (in `native/`) and licenses of the bundled media dependencies (at the repository root):

```bash
cargo fmt --all --check
python3 scripts/ci/check-media-licenses.py --offline
```

## Commits and pull requests

Commits use [Conventional Commits](https://www.conventionalcommits.org/) in English, lowercase: `type(scope): imperative subject`, the scope being optional.

| Type | Purpose |
| :--- | :--- |
| `feat` | user-visible feature |
| `fix` | bug fix |
| `refactor` | code change, same behavior |
| `perf` | measured performance gain |
| `test` | tests only |
| `docs` | documentation only |
| `build`, `ci`, `chore` | packaging, CI, maintenance |
| `revert` | revert a commit |

Merge `main` into your branch when it falls behind, never rebase a pushed branch, keep each commit buildable, and drop fixup or wip commits. Never commit secrets, personal data, media files, real hosts or generated artifacts. Never edit `VERSION` or `docs/releases/`.

In the pull request description, state: problem and cause, approach, exact checks and platforms tested, risks, and documentation updates.

## Dependencies and license

A new dependency requires justification in the pull request: need, alternatives, a license compatible with distribution under MIT, maintenance status, offline operation and footprint.

Contributions are accepted under the [MIT license](../LICENSE).
