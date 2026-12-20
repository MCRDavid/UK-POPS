# Data licences

Every source keeps its own licence and gets a row here (CLAUDE.md). The site's own copy is
`site/templates/pages/data-licences.html.j2`; keep the two in step.

## The project's own dataset

| What | Licence | How to credit |
|---|---|---|
| Council and space files in `data/`, and downloads built from them | Open Data Commons Open Database License (ODbL) 1.0, https://opendatacommons.org/licenses/odbl/1-0/ (decision D1, 13 December 2026, ADR 0003) | "UK-POPS", linking to the repository, and naming ODbL 1.0. Adapted databases shared in public must also be under ODbL 1.0 |

Each space lists its own sources, which keep their publishers' terms.

## Sources used in the data files

| Source | Used for | Licence | Credit |
|---|---|---|---|
| planning.data.gov.uk (Ministry of Housing, Communities and Local Government) | Council codes in `data/councils/` (ONS code, local planning authority code, organisation) | Open Government Licence v3.0, as recorded in blueprint section 4 (checked 10 December 2026; not re-read on 13 December 2026) | Named as the source in each council file; to be credited on the data licences page with the council pages (task 6) |
| Council websites (Manchester, Salford) | Register addresses and what each council says about copyright; facts about each space read from decision notices and other planning documents on the councils' registers | Council terms; facts only, in our own words, with at most a one-sentence quotation | Linked as the source in each council and space file |
| postcodes.io (ONS Postcode Directory, OS Open Names) | The centre point of a postcode, where a space's documents give only an address (said in its `how_placed`) | postcodes.io code is MIT; Great Britain postcode data under the OS OpenData licence (postcodes.io about page, read 13 December 2026) | "Contains Ordnance Survey data © Crown copyright and database right 2024. Contains Royal Mail data © Royal Mail copyright and database right 2024. Contains National Statistics data © Crown copyright and database right 2024" (as postcodes.io states). |
| OpenStreetMap, searched with Nominatim (nominatim.openstreetmap.org), and outlines fetched with the Overpass API (overpass-api.de) | A point for a space that is mapped in OpenStreetMap, where the council documents give no postcode or only a building address (said in its `how_placed`, with the OpenStreetMap object as a source). The outline of a space in `data/outlines/` and `spaces-outlines.geojson`, where its file names the OpenStreetMap ways or relations (ADR 0008). The main Overpass instance allows occasional, non-substantial use (wiki.openstreetmap.org/wiki/Overpass_API, read 14 December 2026) | Open Database License (ODbL) 1.0, the same licence as this dataset (openstreetmap.org/copyright, read 14 December 2026). Nominatim's usage policy allows light use: at most one request a second, an identifying User-Agent, and attribution (operations.osmfoundation.org/policies/nominatim, read 14 December 2026) | "© OpenStreetMap contributors", on the data licences page and linked from each space that uses it |

## Lead sources (never published)

| Source | Used for | Licence |
|---|---|---|
| HM Land Registry, "UK companies that own property in England and Wales" (formerly CCOD), downloaded with the owner's free account (API key or by hand) | `leads/ccod.py` lists titles near a space as leads; a person then confirms the owner from a primary document, which becomes the source. Rows are never committed or republished | HM Land Registry's own licence for the dataset (read 20 December 2026, summary in docs/research/land-registry-companies-data-2026-12-20.md). Not compatible with republishing under ODbL (clauses 4.1(e), 4.2(a)); publishing needs "Information produced by HM Land Registry. © Crown copyright" and the year (clause 5). Used for research only; each space page where it was used, and the data licences page, shows the clause 5 statement (source kind `land_registry`) |

## The background map and software served with the site

| What | From | Licence | How it is credited |
|---|---|---|---|
| Background map files (vector tiles) | OpenFreeMap, `https://tiles.openfreemap.org/styles/liberty` (and its Dark style) | Map data from OpenStreetMap under the ODbL; tiles built to the OpenMapTiles schema. Used under OpenFreeMap's terms (https://openfreemap.org/tos/) | MapLibre's attribution control, always expanded, shows the style's own credit. The page footer repeats it. Text only, no logos |
| MapLibre GL JS (the version pinned in `package.json`) | npm package `maplibre-gl`, copied into the build by `pipeline/build_site.py` | BSD-3-Clause (its `LICENSE.txt`, published at `vendor/maplibre-gl/LICENSE.txt`) | Data licences page, and `vendor/maplibre-gl/THIRD_PARTY_NOTICES.txt` with the licence of each package it depends on |

The OpenFreeMap row follows OEVM's DATA_LICENCES.md (read for this project on 13 December
2026), which recorded the style's credit on 8 October 2026. The credit text itself comes
from the style at run time, so it stays current. Tests use a local style and never contact
OpenFreeMap.
