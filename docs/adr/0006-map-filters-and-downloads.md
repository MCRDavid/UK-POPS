# ADR 0006: The map, filters, space pages and downloads

Date: 13 December 2026. Status: accepted (blueprint task 6; the owner's decisions D1 and D3
in ADR 0003 set the licence and the "Customers only" filter).

## Context

Blueprint sections 6.1 to 6.3 ask for a map with symbols for each access basis group and a
key, filters, a text search, zoom and pan buttons, a details panel built with
`textContent`, space pages, council pages and downloads. Everything must work without
JavaScript, store nothing on the device and contact no host other than OpenFreeMap.

## Decision

- **Built from validated data.** `pipeline.build_site` runs `pipeline.validate` first and
  stops on any problem. `--data` builds from another folder; the tests use the fictional
  fixtures, never `data/`.
- **Four symbol groups**, each with its own shape and colour, and a white ring so it shows
  on the light and the dark map: circle for a legal duty (planning agreement, planning
  condition, public highway, lease or licence), square for public land or open by the
  owner's choice, triangle for "Customers only", diamond for "Not yet confirmed". A space
  that is not open now (proposed, approved, being built, closed or status unknown) gets the
  hollow, dashed version. The build writes each symbol as an SVG file once; the map, its
  key, the list and the space pages all use the same files, and the key says each one in
  words, so colour and shape are never the only cue.
- **Filters** (council, what keeps it open, level, status, "Hide Customers only", "Only
  places recorded as free to enter" and a search over names and other names) filter the
  list and the map together. Level is grouped as ground, above street level (podium,
  walkway, rooftop) or indoors; status as open, not open yet, closed or not known. The
  filters live in the page address after `?`, written with `history.replaceState`; the
  map position stays after `#`. Without JavaScript the form stays hidden and the full list
  shows.
- **Details** open in a native modal `dialog`, filled with `textContent`. The browser moves
  focus in, makes the rest of the page inert and closes it on Escape; focus then returns to
  the map. No MapLibre popups.
- **Pages:** one for each space (all facts, sources with their dates, a "may be out of
  date" note after 18 months, a link to show it on the map) and one for each council
  (its spaces, planning register, published section 106 lists, document terms, sources).
- **Downloads** on `/data/`: `spaces.geojson` (one point per space, with the licence and
  attribution as foreign members, which RFC 7946 allows) and `spaces.csv`, both under
  ODbL 1.0. CSV text that starts with `=`, `+`, `-`, `@`, a tab or a carriage return gets a
  leading apostrophe, so spreadsheet programs cannot read it as a formula.

## Update, 13 December 2026: who owns each space

The owner asked for council-owned open spaces to show on the map with their own colour,
and for unknown ownership to show clearly. Each symbol now carries two things:

- **Shape:** what keeps it open (the four access basis groups above), as before.
- **Colour and a letter inside:** who owns it. P private owner (purple), C council or
  other public body (blue), M public and private partnership (teal), N charity or
  university (brown), ? owner not yet confirmed (grey; pink from 18 December 2026, see ADR 0009).

The key lists shapes, owner letters and filled or hollow separately, in words. A "Who owns
it" filter joins the others (`?owner=`), the list, council pages, space pages and the map's
summary dialog name the owner group, and the downloads add `ownership_type` (and, in the
GeoJSON, `owner_group`). The build writes one symbol for every shape, owner and open or
not open (40 files) and lists them in `assets/config.json`.

## Outlines later (built in ADR 0008)

Outlines from OpenStreetMap are a later step. The plan, so nothing built now blocks it:

- An optional `location.outline` in a space file: the OpenStreetMap element (way or
  relation id) and a source id pointing at a source of kind `openstreetmap` with the date
  it was read. The geometry itself would be fetched and stored by a pipeline step, not
  typed by hand.
- The point stays required. It places the symbol, and the list, filters and CSV keep using
  it. Outlines would go in a separate `spaces-outlines.geojson` drawn as a second map
  layer under the symbols, so the point file and its download do not change shape.
- OpenStreetMap data is ODbL 1.0, the same as this dataset (ADR 0003), and needs its own
  credit line on the data licences page.

## Left out

- The schema.org `Dataset` description on `/data/` (blueprint 6.5) would need a JSON-LD
  block inside the page, and the tests refuse any inline script. Left for a later task.
  (Added on 1 January 2027. Browsers treat the block as data and never run it, so the
  tests allow that one type and still refuse every inline script.)
- Points on the map still cannot be reached by keyboard; the list has the same spaces, and
  the accessibility statement says so.

## Update, 24 December 2026

Symbols, filters and details were changed for hundreds of spaces: see ADR 0012.
