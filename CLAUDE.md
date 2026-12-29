# CLAUDE.md

## What this is
A free, open map and directory of privately owned public spaces (POPS) in the UK, starting
with Manchester and Salford. Static site on GitHub Pages, deployed by GitHub Actions; Python
build that validates one YAML file per space. A personal, experimental, AI-assisted
learning project run by one hobbyist. The plan is docs/BLUEPRINT.md; decisions go in
docs/adr/; the session log is docs/PROGRESS.md.

Sister project: OEVM (https://github.com/MCRDavid/OEVM). Reuse its patterns for the map,
privacy, CI, pre-commit and deploy (see its docs/adr/0008-map-front-end.md and
docs/PRIVACY_AND_COOKIES.md), never its charger-specific code or rules.

## Commands
Keep these accurate as tasks add commands. Run them from the repository root.
- Install: uv sync, then npm ci
- Lint: uv run ruff check . && uv run ruff format --check .
- Test: uv run pytest -q, and npm test for the timer Worker (timer/worker.js)
- Audit packages: npm audit, and pip-audit on an export of uv.lock (see .github/workflows/ci.yml)
- Secret scan and file checks: uv run pre-commit run --all-files
- Validate data: uv run python -m pipeline.validate (add --data tests/fixtures/data for the fictional fixtures)
- Export JSON Schema after changing schema/models.py: uv run python -m schema.export (CI runs it with --check)
- Build the site: npm ci, then uv run python -m pipeline.build_site --out build (add --offline-style for tests, --data tests/fixtures/data for the fictional fixtures)
- PlanIt lead finder (leads only, never committed): uv run python -m leads.planit --out leads/output (add --fresh to ignore earlier runs), or the "Find leads" workflow (run by hand; its area input searches the other eight Greater Manchester councils, PlanIt only, with leads/config-greater-manchester.yaml)
- Land Registry companies download (leads only; needs UKPOPS_LAND_REGISTRY_API_KEY): uv run python -m leads.ccod_fetch --out leads/output (or --zip FILE for a file downloaded by hand), or the "Find owners" workflow (run by hand with an age public key; its results are encrypted to it because artifacts here are public)
- Land Registry companies reader (leads only): uv run python -m leads.ccod --file leads/output/ccod-area.csv --out leads/output (add --space ID for one space, --title NUMBER for a title named in a document)
- Council register finder (leads only; headless browser, set CHROME_PATH): uv run python -m leads.register --out leads/output (add --references FILE for a lead CSV, --max-pages N for a short test, --fresh to ignore earlier runs). The "Find leads" workflow runs it after PlanIt. It skips applications already read: by an earlier run, cited by a space file, or listed in leads/already-read.csv (council, reference, day read and whether it was decided then; add to it after reading applications by hand, always for undecided ones)
- Nightly start: a Cloudflare Worker in timer/ (deployed from main by Cloudflare) starts "Find leads" at 21:13 UTC; GitHub's schedule is the backup; leads/nightly_guard.py stops automatic runs outside 18:00 to 06:00 UK time or after tonight's run worked (ADR 0005)
- Document reader (leads only; reads the register finder's flagged PDFs in memory, never keeps them; scanned pages need tesseract and pdftoppm for OCR): uv run python -m leads.documents --files leads/output/register-files.csv --out leads/output (add --max-files N for a short test). The "Find leads" workflow runs it after the register finder. Files it does not reach wait in cache/document-queue.csv for the next run
- Register probe (how a register's pages look, names removed): uv run python -m leads.register_probe, or the "Probe council registers" workflow
- S106 schedule reader (leads only): uv run python -m leads.s106_schedule --out leads/output (or --pdf FILE)
- Nearest postcode, ward and stop for each space (data/places.json; run after adding spaces or moving points): uv run python -m pipeline.places --changed
- What OpenStreetMap shows inside each outline (data/osm-details.json; run after adding or changing outlines): uv run python -m pipeline.osm_details --changed
- Fetch outlines (OpenStreetMap shapes for spaces with location.outline.osm; needs Overpass, which the Claude cloud cannot reach): uv run python -m pipeline.outlines (add --space ID, or --out DIR), or the "Fetch outlines" workflow (run by hand, artifact to commit)
- Browser, storage and accessibility tests: uv run pytest -q -m e2e (set CHROME_PATH if Playwright has no browser of its own; CI sets UKPOPS_REQUIRE_SITE_TESTS=1 so missing tools fail)

## How to work
- Commit and push after every working step and before anything long, so nothing is lost if
  the session ends.
- One branch and one pull request per task. Never push to main (the only exception is the
  first commit of an empty repository). The owner said on 13 December 2026 that Claude may
  merge its own pull requests to keep the project moving, but only when every check is
  green.
- Update docs/PROGRESS.md at the end of each task: date, what was done, what is next,
  anything blocked or needing the owner.
- Save research findings to files straight away (docs/research/ or the PR description),
  with the URL and the date read.
- Anything marked "decision for the owner" in the blueprint waits for the owner. Record each
  decision, with its date, in docs/adr/.

## Hard rules: accuracy
- Never type a URL, reference number, code, clause number, date or commit SHA from memory.
  Look it up on the day and record where it came from. Otherwise write "unknown" or
  "needs checking".
- Show a legal access basis (public highway, planning obligation, planning condition, lease
  or licence) only with a primary document, its clause or condition number, its URL and
  the date it was checked (blueprint section 3.3). Otherwise show "Not yet confirmed".
- Never infer an access basis from how a space looks, from news or from a lead.
- PlanIt and other discovery tools find leads only. Never publish their records or cite
  them as evidence.
- Tests use fictional fixtures. Real space files hold only sourced facts.

## Hard rules: legal and fairness (general information, not legal advice)
- Neutral, dated, evidenced wording. Never state or imply that anyone is breaking an
  agreement or the law. Do not label a place "pseudo-public".
- Organisations only: never the name of a private individual, signatory, member of staff
  or neighbour, even if a published document includes it.
- No personal details of the repository owner anywhere: no name, home area or places they
  go. Site visits are recorded by month only.
- Link to council documents on the council's own site. Never commit, upload or republish
  council documents, plans or drawings. Write in our own words; quote at most a sentence,
  only where the exact words matter, naming the document and clause.
- Data keeps its source's licence; every source gets a row in DATA_LICENCES.md. Never use
  logos or suggest anyone endorses the project.

## Hard rules: the site
- No cookies, localStorage, sessionStorage, IndexedDB, Cache Storage or service workers.
  No analytics, tracking, embeds, web fonts or scripts from other hosts.
- OpenFreeMap (tiles.openfreemap.org) is the only outside host. Tests never contact it:
  use the offline style with every outside host blocked.
- MapLibre GL JS is served from the site, pinned in package.json. No CDN.
- Text from data goes into pages as text only (Jinja2 autoescaping, textContent), never
  as HTML. No MapLibre popups.
- WCAG 2.2 AA. The list and the space pages work without JavaScript; the map is an extra
  with zoom and pan buttons. Colour is never the only cue.
- Every page shows the short disclaimer and links to the privacy notice, accessibility
  statement, disclaimer, data licences and security policy.

## Hard rules: security
- Never commit or print secrets. There are two Actions secrets: UKPOPS_CONTACT_EMAIL (the
  contact address PlanIt asks for in the User-Agent) and UKPOPS_LAND_REGISTRY_API_KEY (the
  owner's key for HM Land Registry's free data service).
- Pin every action to a full commit SHA with its version in a comment on the same line,
  looked up with git ls-remote or the GitHub API on the day.
- Workflows: contents read by default; only the deploy job gets pages write and id-token
  write; persist-credentials false; no pull_request_target.
- Vulnerabilities, leaked keys and personal data are reported privately (SECURITY.md),
  never in public issues.

## Style
- British English, plain English, no em dashes (pre-commit checks both).
- Short sentences. Explain planning terms the first time they appear.
