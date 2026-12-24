# ADR 0013: Space pages that answer first

Date: 24 December 2026. Status: accepted. Builds on ADR 0006, 0010 and 0012.

## Context

A space page listed every field in a fixed order. For most spaces that meant a column of
"Not known", with the few known facts among them, then long notes on how the point was
placed. The address of the page did not lead back to the space on the map, and nothing
helped a visitor get there. Council-wide rules, such as Salford's orders on dogs and
alcohol, had no place to live except on each space.

## Decision

- **Answers first.** Under the name: whether you can visit, the hours and closures, who owns
  it, what keeps it open, who looks after it, what is there and step-free access. The first,
  the owner and what keeps it open always show, because they are what the site is for. The
  rest show only when a source says.
- **One line for what is missing**, "Not yet known: ...", with a link to the correction form.
  A planned space lists only the owner and what keeps it open, because it has no hours yet.
- **Numbered sources.** Each answer carries the number of its source, which links to the list
  of sources lower down. The title of a source is the link to it.
- **Wording that claims no more than the sources do.** "Yes, as far as the sources show", not
  "Open". A step-free note says when it comes from a plan.
- **Ways there.** A link opens the space on the map. For a space that is open, or may be,
  plain links open its point in Google Maps and OpenStreetMap. Nothing is loaded from
  either; the browser only goes there if someone follows the link.
- **Close by.** Up to four spaces within a kilometre, with rounded straight-line distances.
- **How it was placed** (coordinates, outline and credits) moves into a closed section.
- **Rules for a whole council area** are held once, in `area_rules` in the council's file,
  and shown on its page and, folded, on the pages of its spaces that are not still planned.

New optional fields: `area_rules` for a council; for a space `access.hours_kind`,
`access.step_free_note`, `access.step_free_source` and `features`; and the kinds of space
`community_garden`, `waterside` and `nature`. A claim about step-free access now needs a
source of its own. The map's filters offer "When it is open" and "What is there" once a
space has those facts.

## Consequences

- Summaries no longer need to say what is not known, because the page does.
- Two columns are new in the CSV download (`hours_kind`, `step_free`) and one lists the
  features. The GeoJSON download has the same.
