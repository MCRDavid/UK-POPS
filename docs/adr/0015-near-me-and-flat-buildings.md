# ADR 0015: "Near me", and buildings drawn flat

Date: 24 December 2026. Status: accepted. Builds on ADR 0012. Replaces the line "No
geolocation in version 1" in blueprint section 6.2.

## Context

Someone out walking with a phone had to find themselves on the map or type a postcode to
see what was close. Close in, the background map drew buildings standing up, with dark
sides that lay over the squares and lanes between them.

## Decision

- **A "Near me" button on the map.** It asks the browser for the position only when pressed.
  The map then shows a blue dot labelled "You" and moves to the closest spaces, and the
  list beside it puts the nearest first, each with a distance.
- **The position stays in the page.** It is not stored, sent or written in the address. The
  map's position normally goes in the address after the #. Once the button has been used it
  is left out until the page is left or loaded again, so a shared link does not give away
  where someone is. The site writes that part of the address itself for this reason,
  instead of leaving it to MapLibre.
- **Plain words when it cannot help:** the position was refused or not found, no space
  matches the filters, or the nearest space is more than about 50 miles away. If the device
  is unsure of the position by more than 200 metres, the page says so.
- **Buildings are drawn flat** on the light background map: the standing layer is hidden and
  the map's own flat layer is shown close in too. The background is still OpenFreeMap's
  Liberty style. The dark style already draws them flat.

## Consequences

- The privacy notice has a section on the button. The background map service gets requests
  for the area around the person, as it does for any part of the map someone looks at.
- Distances are in a straight line and rounded to 50 metres. A space whose point shows only
  its general area says so beside its distance.
- If OpenFreeMap renames its building layers, the map falls back to the standing buildings.
