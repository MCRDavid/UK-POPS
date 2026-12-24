# ADR 0014: What OpenStreetMap shows inside an outline

Date: 24 December 2026. Status: accepted. Builds on ADR 0008 and 0013.

## Context

Lighting, toilets, seats and steps matter to people deciding whether to visit, but planning
documents and owners' websites rarely mention them. OpenStreetMap's volunteers have mapped
many of them. Its data is under the ODbL 1.0, so it cannot go into our own space files,
which are under CC BY-NC 4.0.

## Decision

- `python -m pipeline.osm_details` asks an Overpass server what is mapped inside each
  outline and writes `data/osm-details.json`. That file is OpenStreetMap data under the
  ODbL, kept apart like the points and outlines.
- It keeps only kinds of thing, not shapes or counts: most paths lit or not lit, mostly paved
  or unpaved, steps, kissing gates or cycle barriers, benches, picnic tables, toilets,
  drinking water, play area, exercise equipment, cycle parking, fountain and art.
- A thing counts when its middle is inside the outline or within 3 metres of it (6 metres of
  a route's line). Things marked as private or for customers are left out. "Most paths" and
  "mostly" need at least half the length of the paths inside to carry that tag.
- The space's page shows it as the last answer, "On OpenStreetMap", with the credit, the
  date it was read, and a note that volunteers mapped it and we have not checked it. It
  never says that something is missing, because a gap in the map proves nothing.
- Only a space that is open, partly open or not known if open is looked up. A planned space
  has nothing on the ground to map yet.
- It goes in the ODbL download (`osm-geometry.geojson`, as `shows`), never in
  `spaces.geojson`, `spaces.csv` or the index the filters read. So it does not drive the
  filters, and never fills "What is there" or "Step-free access", which need a source.

## Consequences

- An entry is left out of the site as soon as its outline changes, until the command is run
  again with `--changed`. It is run by hand, with few requests, to respect the free server.
- Steps are a warning, not an answer: a space with steps may also have a step-free way in.
- A mapped thing can be out of date. The date shown is when the map was read, not when
  somebody last looked at the place.
