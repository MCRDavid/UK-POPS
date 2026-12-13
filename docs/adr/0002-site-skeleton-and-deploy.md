# 0002: Site skeleton and deploy

Date: 2026-12-13. Status: proposed (in the pull request for blueprint task 3).

Blueprint task 3: Jinja2 templates with autoescaping; a home page saying the map is
coming, with the privacy, accessibility, disclaimer, about and data licences pages;
MapLibre copied into the build; an offline map style for tests; `deploy.yml`; the
browser, storage, axe and Lighthouse tests of sections 7.3 and 8.5.

## Decisions

- **Templates, not hand-copied pages.** Unlike OEVM, every page is rendered from
  `site/templates/` by `pipeline/build_site.py` with Jinja2. Autoescaping is on for every
  template, and undefined values are errors. Pages link relative to their own folder, so
  the site works under `/UK-POPS/`; the 404 page links from the site's root path because
  GitHub Pages serves it at any depth.
- **A security page** is added alongside the pages the task names, because CLAUDE.md asks
  every page to link to the security policy.
- **MapLibre GL JS 6.22.0** is the newest release on 13 December 2026. Its
  `maplibre-gl-shared.mjs` is an empty file in the published package and nothing imports
  it, so only the main module, the worker and the CSS are copied (OEVM copies four files
  for 6.21.0). A test fails if the main module ever imports a file that is not copied.
- **A map preview** with no data on the home page, so MapLibre, the Content Security
  Policy, the request guard and the storage tests are proved before real data arrives.
  It opens on the point of the blueprint's fictional example (section 3.2), at zoom 12,
  and keeps its position in the address after the #. Six real buttons zoom and move it;
  with reduced motion they jump instead of animating.
- **Browser tests serve the build under `/UK-POPS/`** and return the 404 page for missing
  addresses, as GitHub Pages does. Chromium runs with every host but this computer
  blocked. axe-core runs on every page on a phone and a wide screen, with the WCAG 2.2 A
  and AA tags (it is injected as an inline script, so that browser profile alone
  bypasses the Content Security Policy). Lighthouse must score 0.95 or more for
  accessibility on a phone.
- **Two deploy jobs.** `build` can only read; `deploy` alone gets `pages: write` and
  `id-token: write`. Failed deploys are retried twice, as in OEVM.

## Not done yet

- Testing by hand (keyboard, NVDA, VoiceOver, 400% zoom, Windows high contrast) and
  `docs/ACCESSIBILITY_TESTS.md` (task 9).
- Open Graph image, structured data and the data page (tasks 6 to 8).
- Checking that GitHub Pages sets no cookie on the live site (after the first deploy).
