# Data licences

Every source keeps its own licence and gets a row here (CLAUDE.md). The site's own copy is
`site/templates/pages/data-licences.html.j2`; keep the two in step.

## The project's own dataset

| What | Licence | How to credit |
|---|---|---|
| Council and space files in `data/`, and downloads built from them | Open Data Commons Open Database License (ODbL) 1.0, https://opendatacommons.org/licenses/odbl/1-0/ (decision D1, 13 December 2026, ADR 0003) | "UK-POPS", linking to the repository, and naming ODbL 1.0. Adapted databases shared in public must also be under ODbL 1.0 |

There is no real space data yet. Each space lists its own sources, which keep their
publishers' terms.

## The background map and software served with the site

| What | From | Licence | How it is credited |
|---|---|---|---|
| Background map files (vector tiles) | OpenFreeMap, `https://tiles.openfreemap.org/styles/liberty` (and its Dark style) | Map data from OpenStreetMap under the ODbL; tiles built to the OpenMapTiles schema. Used under OpenFreeMap's terms (https://openfreemap.org/tos/) | MapLibre's attribution control, always expanded, shows the style's own credit. The page footer repeats it. Text only, no logos |
| MapLibre GL JS (the version pinned in `package.json`) | npm package `maplibre-gl`, copied into the build by `pipeline/build_site.py` | BSD-3-Clause (its `LICENSE.txt`, published at `vendor/maplibre-gl/LICENSE.txt`) | Data licences page, and `vendor/maplibre-gl/THIRD_PARTY_NOTICES.txt` with the licence of each package it depends on |

The OpenFreeMap row follows OEVM's DATA_LICENCES.md (read for this project on 13 December
2026), which recorded the style's credit on 8 October 2026. The credit text itself comes
from the style at run time, so it stays current. Tests use a local style and never contact
OpenFreeMap.
