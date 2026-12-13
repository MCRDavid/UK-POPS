# Progress log

Newest entry first. Each session adds an entry at the end of every task and before
anything long: the date, what was done, what is next, and anything blocked or waiting for
the owner. Keep entries short and factual.

## 2026-12-13: task 1, scaffold and CI (branch claude/project-thread-dwj09t)

Done:
- Task 0: the starter pack was pushed as the first commit on `main` (the repository had no
  commits when checked by `git ls-remote` on 13 December 2026).
- LICENSE (Apache-2.0, copied from OEVM), `.gitignore`, `.python-version` (3.12),
  `pyproject.toml` and `uv.lock` (pydantic, pyyaml, jinja2; dev: pytest, ruff, pre-commit,
  jsonschema, playwright), `package.json` and `package-lock.json` (maplibre-gl 6.22.0,
  axe-core 4.14.1 and lighthouse 13.8.0, each pinned exactly).
- `.pre-commit-config.yaml` as in OEVM (detect-secrets v1.5.0 with a fresh, empty
  `.secrets.baseline`, pre-commit-hooks v6.0.0, the em dash and British spelling hooks).
- `.github/workflows/ci.yml`: lint, format, tests, pip-audit 2.10.1 on an export of
  `uv.lock`, `npm audit`, every pre-commit hook on every file and the fake key canary.
- Tests that every action is pinned to a 40-character SHA with its version comment, that
  workflows are read-only by default, never use `pull_request_target` and never keep the
  checkout token.

Action pins, looked up with `git ls-remote` on 13 December 2026 (newest release tag):

| Action | Version | Commit |
|---|---|---|
| actions/checkout | v7.0.1 | 3d3c42e5aac5ba805825da76410c181273ba90b1 |
| actions/setup-node | v7.2.0 | 8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce |
| astral-sh/setup-uv | v10.4.2 | 36300bab3f61b84e19f32b6bd26b7897f3c7e951 |
| actions/cache | v6.1.0 | 55cc8345863c7cc4c66a329aec7e433d2d1c52a9 |
| actions/upload-pages-artifact | v5.0.0 | fc324d3547104276b827a68afc52ff2a11cc49c9 |
| actions/deploy-pages | v5.0.1 | 368f82528645a54fb793d4d04e342629a3f51346 |

Blueprint points found out of date (not worked round; for the owner):
- Section 10 says `astral-sh/setup-uv` is on v7. The newest release on 13 December 2026 is
  v10.4.2, which is what CI uses.
- Section 8.3 checked MapLibre GL JS 6.21.0. The newest release on 13 December 2026 is
  6.22.0 (npm), which is pinned. Its storage check is repeated in task 3 by a test.
- OEVM's own workflows (commit 9c0b50f) refer to actions by tag (for example
  `actions/checkout@v7`), not by commit SHA. UK-POPS pins SHAs as the blueprint asks.

Next: task 2, schema and validator.

## 2026-12-13: starter pack prepared (chat, before the first session)

Done:
- Blueprint, CLAUDE.md, README, SECURITY.md, GitHub settings checklist, this log and the
  Dependabot configuration written in a chat with Claude, from research on 10 and 13
  December 2026 (sources in blueprint section 15).
- The Dependabot file was checked against the Dependabot schema bundled with
  check-jsonschema 0.40.0: valid.
- OEVM read for patterns at commit 9c0b50f (11 December 2026).

State of the repository:
- `MCRDavid/UK-POPS` is public and had no commits when checked on 13 December 2026.
- The owner reports that GitHub's security settings are switched on and that the Pages
  source is set to GitHub Actions. Not yet checked by Claude (docs/GITHUB_SETTINGS.md).

Next:
- Task 0 if the repository is still empty, then blueprint tasks 1 to 3.

Waiting for the owner:
- Decisions D1 to D7 in blueprint section 13.
