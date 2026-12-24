# ADR 0009: Map first, key on the map, coloured labels, list on its own page

Date: 18 December 2026. Status: decided (the owner asked for it on 18 December 2026).

## Context

The home page opened with a long list of spaces, then the key, then the map at the bottom.
Most spaces have an unknown owner, access basis and status, so most symbols and labels
were grey. The owner asked to move the map to the top, put the key in a pop-out on the
map, add colour to the labels ("every grey at the moment is a bit dull") and move the list
of all spaces to its own page.

## Decision

- **Home page (`/`):** a short heading and lead, then the map. The zoom and move buttons
  sit under it, then the filters, then a short "About the map" section with links to the
  list, each council and the downloads. The page is wider (64rem) than text pages (50rem).
- **Key:** a `<details>` element over the map's top left corner ("Key to the map"). It
  opens and closes without JavaScript, by keyboard and by touch. Its panel scrolls and can
  take keyboard focus.
- **List of all spaces (`/spaces/`):** the list by council, with the same filters. It is
  in the main navigation ("Map", "All spaces", "About", "Data"), and space and council
  breadcrumbs point to it. The space pages already live under `spaces/`.
- **Filters on both pages:** filters.js reads list items on the list page and
  `assets/space-filters.json` (the same facts, written by the build) on the map page. The
  filters stay in the page address, and a link ("Show these spaces as a list" or "...on
  the map") carries them to the other page.
- **Colour:** what keeps a space open, who owns it and its status are shown as coloured
  labels with their meaning in words. Owner labels use the owner colours of the map.
  "Not yet confirmed" (owner or basis) is pink `#c2185b` instead of grey `#4d4d4d`;
  unknown status is indigo `#3949ab`. Hollow map symbols are tinted with their owner's
  colour. Headings are blue, with a teal band on the header and the filters. Every colour
  pair was checked: text at least 4.5:1 on its background in both themes, symbols at least
  3:1 against the light map.

## Consequences

- Colour is still never the only cue: shapes, letters and words carry every meaning.
- Old links to the home page with filters (`/?owner=...`) still work, and now filter the
  map.
- The deploy check also looks for `spaces/index.html` and `assets/space-filters.json`.

## Update, 24 December 2026

Layout, filters and symbols were changed for hundreds of spaces: see ADR 0012.
