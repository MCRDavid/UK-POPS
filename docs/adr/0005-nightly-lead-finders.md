# ADR 0005: The lead finders run every night, started by a Cloudflare timer

Date: 13 December 2026. Status: decided by the owner.

## Context

The owner asked for "Find leads" to run and update on its own rather than by hand, and
pointed to OEVM, where GitHub's schedule started runs six to seven hours late or not at all
and a Cloudflare Worker timer now starts them (OEVM ADR 0024, read 13 December 2026).

## Decision

- A Cloudflare Worker, `uk-pops-timer` (timer/), asks GitHub to start "Find leads" on main
  at 21:13 UTC each night, through the workflow dispatch API, with `started_by: timer`. It
  never contacts PlanIt or a council. It retries up to three times, a minute apart, when
  GitHub is busy. It uses one secret, `GITHUB_DISPATCH_TOKEN`: a fine-grained token for
  UK-POPS only, with Actions read and write and nothing else, set in Cloudflare and never
  in the repository.
- GitHub's schedule is the backup, at 23:43 and 02:43 UTC.
- The first job, `leads/nightly_guard.py`, lets an automatic run go ahead only inside
  PlanIt's 18:00 to 06:00 window (UK time) and only if no run on main in the last 12
  hours had a finder job (PlanIt or council register) that ran and succeeded. A run the
  guard stopped also ends "success", so the guard checks each run's jobs; counting the
  run alone let a daytime run of GitHub's schedule stop the timer run on 16 December
  2026. A run by hand always goes ahead. If GitHub cannot be
  asked, the run goes ahead: the finders only ask for changes, so a repeat costs little.
- The S106 schedule reader runs only by hand, because Manchester's site refuses automated
  clients and a nightly request would only repeat a refusal.
- Nightly runs keep the finders' state in the Actions cache fresh (GitHub removes a cache
  unused for 7 days), so each night asks only for what changed.
- Cloudflare's free plan allows five Cron Triggers per account (OEVM ADR 0024); OEVM's
  relay uses three, so this is the fourth.

## What "update on its own" means

The finders refresh the review queues (workflow artifacts, kept 7 days). Nothing is
published on the site automatically: a space still needs its primary documents checked
(blueprint section 3.3).
