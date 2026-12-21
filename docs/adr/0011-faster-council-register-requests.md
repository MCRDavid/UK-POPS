# 0011: Faster requests to council registers

Date: 21 December 2026. Status: accepted. Replaces D7 in ADR 0003.

## Context

The register finder waited at least 5 seconds between pages (D7). Each register page takes
about 6 to 7 seconds to load and settle in a headless browser, so a night reached only a
few hundred pages. Neither council register publishes a limit for automated use, and both
robots.txt files allowed all crawlers when read on 13 December 2026. Each council's general
website terms for automated use still need checking.

## Decision

- The gap between pages is at least 1 second (leads/register.py, MIN_GAP_SECONDS), and the
  document reader uses the same floor.
- Pages are still opened one at a time, by one browser. The finder does not run pages in
  parallel: each page makes about 25 to 30 requests to the council's site while it loads,
  so parallel pages would multiply the load on a public service.
- The finder still stops on HTTP 401, 403, 429 or 503 and on any bot check, and never works
  round them. It still identifies itself honestly in its User-Agent.

## Consequences

About 9 pages a minute instead of 4. With the time limit of 150 minutes a night, up to
about 1,200 pages. If a council asks us to slow down or a register starts refusing pages,
the gap goes back up.
