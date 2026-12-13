# GitHub settings to check

These settings live in the repository's settings on GitHub, not in its files. The owner
reports switching on the security settings and setting the Pages source to GitHub Actions
on 13 December 2026. Use this list to check each one, and tick it here in a pull request.

Menu names follow OEVM's notes from October 2026. GitHub renamed several in 2026, so the
screen may differ slightly: the **Security** tab may be called **Security and quality**,
and the settings page may be called **Advanced Security** (older pages: **Code security**).
All of these are free for public repositories.

## 1. Private vulnerability reporting

- [ ] **Settings > Advanced Security > Private vulnerability reporting: Enable.**
- [ ] Check it works: open
  `https://api.github.com/repos/MCRDavid/UK-POPS/private-vulnerability-reporting` in a
  browser. No sign-in is needed. It should show `"enabled": true`. (The owner's own view of
  the report form is not a good check, because the owner can always open it.)
- [ ] For an email when someone reports: **Watch > Custom > Security alerts**, then make
  sure email is on under https://github.com/settings/notifications.

## 2. Dependabot

- [ ] **Dependabot alerts: Enable.**
- [ ] **Dependabot security updates: Enable.**
- [ ] After task 1 is merged, check **Insights > Dependency graph > Dependabot** shows no
  errors for `.github/dependabot.yml`. GitHub's dependency graph may not read `uv.lock`, so
  CI also runs pip-audit (blueprint section 10).

## 3. Secret Protection

- [ ] **Secret Protection: Enable.**
- [ ] **Push protection: Enable.**

## 4. Code scanning

- [ ] **CodeQL analysis: Set up > Default.** If it could not be switched on while the
  repository was empty, switch it on after task 1 is merged, so it finds the Python,
  JavaScript and workflow files.

## 5. Actions

- [ ] **Settings > Actions > General > Workflow permissions:** the read-only option, and
  leave **Allow GitHub Actions to create and approve pull requests** unticked.
- [ ] Optional, only after every workflow is pinned to commit SHAs (task 1):
  **Require actions to be pinned to a full-length commit SHA**. It also blocks tag
  references inside composite actions, so afterwards check that CI, CodeQL and Dependabot
  still run, and switch it off if they do not.

## 6. Protect the main branch (after the first commit exists)

A ruleset cannot protect `main` until `main` exists, so do this after task 0.

- [ ] **Settings > Rules > Rulesets > New branch ruleset.** Name it "Protect main",
  enforcement **Active**, target the default branch.
- [ ] Tick **Require a pull request before merging**, with **0** required approvals (GitHub
  does not let you approve your own pull request).
- [ ] Tick **Require status checks to pass**, and add the CI checks once task 1 has run on a
  pull request (GitHub only offers checks it has seen recently).
- [ ] Keep **Block force pushes** and **Restrict deletions** ticked.

## 7. GitHub Pages

- [ ] **Settings > Pages > Build and deployment > Source: GitHub Actions.**
- [ ] **Settings > Environments > github-pages > Deployment branches and tags:** `main` only.
- [ ] After the first deploy, note the site address in docs/PROGRESS.md (expected:
  `https://mcrdavid.github.io/UK-POPS/`).

## 8. Labels for the issue forms (task 7)

- [x] Create the labels `correction`, `suggestion` and `privacy` at
  `https://github.com/MCRDavid/UK-POPS/labels`. Claude created them through the GitHub
  API on 13 December 2026. A new label used by a form must be created there too, because
  GitHub leaves out labels that do not exist.

## 9. Your account

- [ ] Two-factor authentication on for the GitHub account.
- [ ] **Settings > Emails > Keep my email addresses private** ticked.

## 10. The nightly timer (Cloudflare Worker, ADR 0005)

GitHub's own schedule can start runs hours late, so a small Cloudflare Worker starts "Find
leads" at 21:13 UTC each night. It uses the same Cloudflare account as OEVM.

1. On GitHub: profile picture > **Settings > Developer settings > Personal access tokens >
   Fine-grained tokens > Generate new token**. Token name `uk-pops-timer`; expiry up to a
   year (note the date); **Only select repositories**: UK-POPS only; **Repository
   permissions > Actions: Read and write**, nothing else. Generate and copy it. Paste it
   only in step 4.
2. In Cloudflare: **Workers & Pages > Create application > Import a repository**. If
   UK-POPS is not listed, use the link to change the **Cloudflare Workers and Pages** app's
   access on GitHub and add UK-POPS (keep **Only select repositories**).
3. Choose UK-POPS. **Project name** `uk-pops-timer` (must match `timer/wrangler.toml`);
   build command empty; deploy command `npx wrangler deploy`; preview builds off;
   Cloudflare Access off; **Advanced settings > Path** `/timer`; API token: let Cloudflare
   create its own build token. Deploy. Then **Settings > Build > Build watch paths**:
   include `timer/*`.
4. In the Worker: **Settings > Variables and Secrets > Add**, type **Secret**, name
   `GITHUB_DISPATCH_TOKEN`, paste the token from step 1, **Deploy**.
5. The Worker's **Settings** should list the trigger `13 21 * * *`. The next night the
   **Actions** tab shows "Find leads (Cloudflare timer)". If not, the Worker's Cron Events
   say why: HTTP 401 means a wrong or expired token; 403 or 404 means it lacks Actions read
   and write on UK-POPS.
6. Before the token expires, regenerate it on GitHub and replace the secret (step 4).
   Until then GitHub's schedule still starts the run, only less reliably.

To stop the timer, delete the secret in Cloudflare and the token on GitHub.

Sources: OEVM's docs/GITHUB_SETTINGS.md (October 2026), which cites GitHub's documentation
for each step; GitHub's changelog on SHA pinning policies (15 August 2025).
