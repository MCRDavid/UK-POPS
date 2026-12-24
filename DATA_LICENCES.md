# Data licences

Every source keeps its own licence and gets a row here (CLAUDE.md). The site's own copy is
`site/templates/pages/data-licences.html.j2`; keep the two in step.

## The project's own dataset

| What | Licence | How to credit |
|---|---|---|
| Council and space files in `data/councils` and `data/spaces`, and the downloads `spaces.geojson` and `spaces.csv` | Creative Commons Attribution-NonCommercial 4.0 International (CC BY-NC 4.0), https://creativecommons.org/licenses/by-nc/4.0/ (from 21 December 2026) | "UK-POPS", linking to the repository, and naming CC BY-NC 4.0. Non-commercial use only |
| Points and outlines from OpenStreetMap in `data/points` and `data/outlines`, what it shows inside the outlines in `data/osm-details.json`, and the download `osm-geometry.geojson` | Open Data Commons Open Database License (ODbL) 1.0, https://opendatacommons.org/licenses/odbl/1-0/ | "© OpenStreetMap contributors". Kept apart from the files above; adapted databases shared in public must also be under ODbL 1.0 |

Each space lists its own sources, which keep their publishers' terms.

## Sources used in the data files

| Source | Used for | Licence | Credit |
|---|---|---|---|
| planning.data.gov.uk (Ministry of Housing, Communities and Local Government) | Council codes in `data/councils/` (ONS code, local planning authority code, organisation) | Open Government Licence v3.0, as recorded in blueprint section 4 (checked 10 December 2026; not re-read on 13 December 2026) | Named as the source in each council file; to be credited on the data licences page with the council pages (task 6) |
| Council websites (Manchester, Salford) | Register addresses and what each council says about copyright; facts about each space read from decision notices and other planning documents on the councils' registers, and from published council reports and web pages. Salford's own public maps (council land, adopted highways, public paths) are read too. The other eight Greater Manchester councils: published reports, web pages, planning documents and the councils' own public maps (council land, adopted highways, public paths) only; their registers are not searched automatically, and a few records on Rochdale's were opened one at a time. A map is read for one fact about one space, with no shapes or lists copied | Council terms; facts only, in our own words, with at most a one-sentence quotation | Linked as the source in each council and space file |
| Web pages of estates, universities, landowners, landscape architects and suppliers, and news reports | Facts that describe a space as open or as public realm, where a planning document has not been read (each space lists the pages used) | Each publisher's own terms, usually copyright with all rights reserved; facts only, in our own words | Linked as the source in each space file |
| NaPTAN (Department for Transport), through naptan.api.dft.gov.uk | The nearest tram stop, railway station or bus stop to each space, in `data/places.json` (written by `pipeline/places.py`) and on its page. The full lists are not kept | Open Government Licence v3.0 (the dataset's entry on data.gov.uk and the footer of beta-naptan.dft.gov.uk, both read 24 December 2026) | "Contains public sector information licensed under the Open Government Licence v3.0" on the data licences page and in the file |
| postcodes.io (ONS Postcode Directory, OS Open Names) | The postcode nearest to each space and its council ward, in `data/places.json`. The centre point of a postcode, where a space's documents give only an address (said in its `how_placed`) | postcodes.io code is MIT; Great Britain postcode data under the OS OpenData licence (postcodes.io about page, read 13 December 2026, and its licences page, https://postcodes.io/docs/licences/, read 24 December 2026) | "Contains Ordnance Survey data © Crown copyright and database right 2025. Contains Royal Mail data © Royal Mail copyright and database right 2025. Contains National Statistics data © Crown copyright and database right 2025" (as postcodes.io states). |
| Planning inquiry libraries (programmeofficers.co.uk) and appeal decisions (Planning Inspectorate) | What a planning inspector decided about a space, and what a planning agreement given to the inquiry says | Decisions are Crown copyright; agreements belong to those who made them. Facts only, in our own words, and linked, never copied | Linked as the source in each space file |
| Companies House (find-and-update.company-information.service.gov.uk) | What an estate management company says it looks after, read from its articles or accounts. Company names only, never people's names | Public register; facts only, in our own words | Linked as the source in each space file |
| OpenStreetMap, searched with Nominatim (nominatim.openstreetmap.org), and outlines fetched with the Overpass API (overpass-api.de or overpass.openstreetmap.fr) or worked out from BBBike's free extract for Manchester (download.bbbike.org) | A point for a space that is mapped in OpenStreetMap, where the council documents give no postcode or only a building address (said in its `how_placed`, with the OpenStreetMap object as a source). The point in `data/points/` and the outline in `data/outlines/` (both in `osm-geometry.geojson`), where its file names the OpenStreetMap ways or relations (ADR 0008). An approximate outline is built from the features mapped around the space. The main Overpass instance allows occasional, non-substantial use (wiki.openstreetmap.org/wiki/Overpass_API, read 14 December 2026) | Open Database License (ODbL) 1.0 (openstreetmap.org/copyright, read 14 December 2026), kept apart from our own facts. Nominatim's usage policy allows light use: at most one request a second, an identifying User-Agent, and attribution (operations.osmfoundation.org/policies/nominatim, read 14 December 2026) | "© OpenStreetMap contributors", on the data licences page and linked from each space that uses it |
| OpenStreetMap, read with the Overpass API (overpass.openstreetmap.fr) | What is mapped inside each outline: lit and paved paths, steps, benches, toilets, play areas and so on. Kinds of thing only, in `data/osm-details.json` (written by `pipeline/osm_details.py`), on the space's page and in `osm-geometry.geojson` (ADR 0014) | Open Database License (ODbL) 1.0 (as above), kept apart from our own facts | "© OpenStreetMap contributors" beside the words on each page |

## Lead sources (never published)

| Source | Used for | Licence |
|---|---|---|
| HM Land Registry, "UK companies that own property in England and Wales" (formerly CCOD), downloaded with a free account | `leads/ccod.py` lists titles near a space as leads for research. Rows are never committed or republished | HM Land Registry's licence for the dataset. Where it was used, pages show "Information produced by HM Land Registry. © Crown copyright" and the year |

## The background map and software served with the site

| What | From | Licence | How it is credited |
|---|---|---|---|
| Background map files (vector tiles) | OpenFreeMap, `https://tiles.openfreemap.org/styles/liberty` (and its Dark style) | Map data from OpenStreetMap under the ODbL; tiles built to the OpenMapTiles schema. Used under OpenFreeMap's terms (https://openfreemap.org/tos/) | MapLibre's attribution control, always expanded, shows the style's own credit. The page footer repeats it. Text only, no logos |
| MapLibre GL JS (the version pinned in `package.json`) | npm package `maplibre-gl`, copied into the build by `pipeline/build_site.py` | BSD-3-Clause (its `LICENSE.txt`, published at `vendor/maplibre-gl/LICENSE.txt`) | Data licences page, and `vendor/maplibre-gl/THIRD_PARTY_NOTICES.txt` with the licence of each package it depends on |

The OpenFreeMap row follows OEVM's DATA_LICENCES.md (read for this project on 13 December
2026), which recorded the style's credit on 8 October 2026. The credit text itself comes
from the style at run time, so it stays current. Tests use a local style and never contact
OpenFreeMap.
