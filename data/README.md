# Data

- `councils/<council-id>.yaml`: one file per council (blueprint section 3.4).
- `spaces/<council-id>/<slug>.yaml`: one file per space (blueprint section 3.2).
- `points/<council-id>/<slug>.geojson`: the point of a space placed from OpenStreetMap,
  whose file gives `location.osm_point` instead of `location.point`. OpenStreetMap data,
  © OpenStreetMap contributors, ODbL 1.0, kept out of the space files (LICENCE.md).
- `outlines/<council-id>/<slug>.geojson`: the outline of a space whose file gives
  `location.outline` (ADR 0008). OpenStreetMap outlines are written by
  `uv run python -m pipeline.outlines` or the "Fetch outlines" workflow, never typed or
  traced from a council plan. OpenStreetMap data is © OpenStreetMap contributors, ODbL 1.0.
- `places.json`: the nearest postcode, ward and stop to each space, written by
  `uv run python -m pipeline.places` (add `--changed` to look up only new spaces and points
  that moved). Never edited by hand. Its sources keep their own licences (DATA_LICENCES.md).
- `osm-details.json`: what OpenStreetMap shows inside each outline, such as lit paths, steps
  and benches (ADR 0014). Written by `uv run python -m pipeline.osm_details`, never by hand.
  OpenStreetMap data, ODbL 1.0: never copy it into a space file.

Fields added since the blueprint (ADR 0013), all optional:

- Council files: `area_rules`, a list of rules that cover the whole area (`title`, `text`,
  `url`, `checked`, and `until` if a source gives the day it ends). Shown on the council's
  page and its spaces' pages, so never repeat them in a space file.
- Space files: `access.hours_kind` (`always`, `daylight` or `set`), beside the exact words in
  `access.hours`; `access.step_free_note` with `access.step_free_source`, which `step_free`
  needs; and `features`, a list of what a visitor would find there (`kind`, an optional short
  `note`, and `source`). Say in a note when something is planned and not seen on site.
- Leave plain "not known" sentences out of a summary: the page lists the missing facts by
  itself. Keep a sentence that says what a named planning document leaves out.

Every value in a real file must come from a source recorded in
the same file, checked on the day it is added. Test files with invented places live in
`tests/fixtures/`, never here.

Check the files with `uv run python -m pipeline.validate`. The JSON Schema files in
`schema/json/` describe the shape of each file for editors; the validator also checks the
publication rules (blueprint sections 3.3 and 3.5).
