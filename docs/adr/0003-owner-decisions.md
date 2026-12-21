# 0003: The owner's decisions D1 to D7

Date: 2026-12-13. Status: accepted (decided by the repository owner on 13 December 2026).

Blueprint section 13 listed seven decisions for the owner. They were answered in the
project chat on 13 December 2026.

## Decisions

- **D1 Data licence: ODbL 1.0.** The project's own compiled dataset (the space and council
  files in `data/` and any downloads made from them) is offered under the Open Data
  Commons Open Database License 1.0, full text at
  https://opendatacommons.org/licenses/odbl/1-0/ (address taken from Open Data Commons'
  summary page, https://www.opendatacommons.org/licenses/odbl/summary/, read 13 December
  2026). ODbL lets anyone share, use and adapt the data if they credit the project, keep
  the licence and share any adapted database under ODbL too. It matches OpenStreetMap's
  licence, so OpenStreetMap footprints can be merged in later. Outside sources keep their
  own licences (DATA_LICENCES.md). The code stays under Apache-2.0.

  The owner's reason, in their words: "ODbL 1.0 because it keeps it public in the spirit
  of POPS being open for public good. I don't want someone taking the data and putting it
  behind a paywall."

  What the licence does for that aim, as far as can be told without legal advice: anyone
  who publicly uses an adapted version of the database must offer that adapted database
  under ODbL 1.0, and anyone who redistributes it behind technical restrictions must also
  make an unrestricted version available (Open Data Commons' summary, read 13 December
  2026). It does not forbid charging, and it covers the database, not every map or report
  made from it ("produced works" need only credit and the licence notice).
- **D2 Code licence: Apache-2.0**, as in OEVM (already in `LICENSE`).
- **D3 Comparison groups: keep both** ("Customers only" and "Public land run by others"),
  clearly labelled. The owner added a requirement: the map and list must have a filter
  that hides "Customers only" spaces, so visitors can see only the spaces that are truly
  free to enter. This belongs to blueprint task 6.
- **D4 Seed list: none.** The owner expects Claude and the site's discovery workflows to
  find candidates. Every candidate still needs primary sources before it is published, and
  leads are never evidence (blueprint sections 4 and 5).
- **D5 Name: "UK-POPS" for now.** Claude is to suggest alternatives for the owner to
  consider later.
- **D6 Custom domain: later, optional.**
- **D7 Request gap: at least 5 seconds** between requests to council sites. Replaced on
  21 December 2026 by ADR 0011 (at least 1 second, one page at a time).

## Consequences

- The data licences page and `DATA_LICENCES.md` name ODbL 1.0 for the project's dataset;
  `data/LICENCE.md` says so in the data folder.
- Task 5 no longer waits for a seed list. Because candidates come from discovery, the
  Phase 2 lead finders (blueprint section 5.2) may be needed before task 5; the order is
  for the owner to confirm.
- Open question, needs checking: OpenStreetMap pairs ODbL with the Database Contents
  License for the individual contents. Whether UK-POPS should do the same has not been
  researched.
