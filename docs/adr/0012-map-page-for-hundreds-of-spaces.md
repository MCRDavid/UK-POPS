# ADR 0012: A map page and lists for hundreds of spaces

Date: 24 December 2026. Status: accepted. Builds on ADR 0006, 0008, 0009 and 0010.

## Context

The site was designed for a handful of spaces and now lists more than 300 in ten council
areas. On a phone, the map began half way down the screen and its symbols covered each
other. Choosing a council or searching did not move the map, so it could look empty. The
list of all spaces was 67 phone screens tall, and most labels said that something was not
known. Two filters could never change anything, because no space had the fact they look for.

Three ways to draw the spaces were compared on the live background map at four zoom levels:
every symbol at one size (as before), numbered clusters, and dots that become symbols.
Clusters hide who owns the spaces, which is the point of the colours. Dots keep it.

## Decision

- **Dots, then symbols, then names.** Below zoom 13.5 each space is a dot in its owner's
  colour; from there it is the lettered symbol; from zoom 15 its name shows too. Open spaces
  are larger and drawn last, so they lie on top.
- **Three fills instead of two.** Filled: open. Pale with a solid edge: not known if it is
  open. White with a dashed edge: planned, being built or closed. Before, "not known" and
  "planned" looked the same.
- **The map follows the filters.** A search or a choice that finds nothing on screen moves
  the map to what it found. "Show every space" goes back out.
- **A card instead of a modal dialog.** Selecting a space opens a card over the bottom of the
  map with its kind, area, labels and the first sentence about it. The map stays in use.
  `?space=` in the address opens a space's card, so a space page can link to it.
- **A list beside the map** (under it on a phone) shows the spaces on screen, open ones
  first, twelve at a time. It is made of ordinary links, so a keyboard or screen reader
  user can reach what the symbols show. The full list keeps its own page.
- **Search** looks at names, other names, areas, kinds of space and descriptions. Every word
  must start a word there, and matches on names come first. On a phone the best six show
  under the box.
- **Quick filters** (open, planned, parks, squares, walkways, access secured) show how many
  spaces each would leave. The rest sit in a panel. A choice made in the panel shows as a
  chip that one tap removes.
- **Filters that could change nothing are left out** by the build and come back by
  themselves. Today that is "Hide customers only" and "Only places recorded as free to
  enter".
- **Labels say only what is known.** Every space has a label for whether it is open. The
  owner and what keeps it open get one only when a source gives them, and each list says so.
  The symbol still shows an unknown owner in pink with a question mark.
- **One index file**, `assets/space-index.json`, serves the map, the search and the filters.
  It holds our own facts only. Points and outlines from OpenStreetMap stay in
  `data/osm-geometry.geojson` under their own licence and are joined in the browser.
- **Routes** drawn as lines in OpenStreetMap show as a thick line, dashed unless open.

## Consequences

- `assets/space-filters.json` is gone; the deploy check looks for `space-index.json`.
- Old links with filters or a map position still work.
- The dots show the owner by colour alone. The lists and the card say it in words, and the
  accessibility statement names the limit.
