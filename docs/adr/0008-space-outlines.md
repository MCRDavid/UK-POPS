# ADR 0008: Shaded outlines for spaces

Date: 14 December 2026. Status: decided (the owner asked for it on 14 December 2026).

## Context

The map showed each space as a symbol at one point, often a postcode centre. The owner
asked for a space's actual area to be shaded wherever it is known, with the symbol kept
for spaces that have only a point. ADR 0006 sketched how ("Outlines later").

## Decision

- A space file may give `location.outline`: `osm` (the OpenStreetMap ways or relations
  that map the space), `source` (a source id) and `how_drawn` (in our own words). The
  point stays required; the list, filters and CSV keep using it.
- An outline comes from OpenStreetMap (source of kind `openstreetmap`, ODbL 1.0, the same
  licence as this dataset) or is drawn by hand on an open base map after a visit (source
  of kind `site_visit`, no `osm`). The validator refuses any other source kind, so an
  outline is never traced from a council plan or drawing, which are copyright.
- The shape is stored in `data/outlines/<council-id>/<slug>.geojson`, one GeoJSON
  Feature, never typed by hand for OpenStreetMap outlines: `python -m pipeline.outlines`
  fetches it from the Overpass API, the read-only service (the editing API's policy
  forbids read-only use; docs/research/outlines-2026-12-14.md). The file records the
  elements, the date fetched, the age of Overpass's data and the credit.
- The validator checks every outline file: a Polygon or MultiPolygon with closed rings
  inside the UK, matching the space's `osm` list, every part within about 300 metres of
  the space's point, and no file without a space that asks for it.
- The map draws outlines under the symbols: a see-through fill in the owner group's
  colour and an edge, solid for open spaces and dashed for the rest. Every space keeps
  its symbol, so shape and letter still carry the meaning and colour is never the only
  cue. Selecting an area opens the same summary as its symbol, and the filters hide
  both. The key explains shaded areas in words.
- Downloads: `spaces.geojson` keeps one point per space (adds `has_outline`), a new
  `spaces-outlines.geojson` holds the outlines with the same properties, and the CSV
  adds `has_outline`. All ODbL 1.0, with the OpenStreetMap credit where used.
- A "Fetch outlines" workflow, run by hand, fetches outlines on GitHub Actions (which can
  reach Overpass) and keeps them as a 7-day artifact to check and commit.

## Consequences

- An OpenStreetMap outline shows what is mapped there today, which may differ from the
  area a planning document covers. Each space page says where its outline came from, and
  the outline is never evidence of an access basis.
- Outlines go stale as OpenStreetMap changes. Fetching again with the workflow refreshes
  them; the file records when.
