# Progress log

Newest entry first. Each session adds an entry at the end of every task and before
anything long: the date, what was done, what is next, and anything blocked or waiting for
the owner. Keep entries short and factual.

## 2027-01-01: ready for Google Search

- Every page already had its own address, title and description, and a place in the sitemap.
- Titles now say what a page is. Space pages add the area ("Angel Square, Manchester"), and
  the home, list, about, data and council pages say "privately owned public spaces".
- Descriptions of space pages use more of the summary when the first sentence is short.
- The sitemap says when the facts on a page were last reviewed.
- Facts for search engines, as JSON-LD data that browsers never run: where each space and
  council page sits in the site, and the downloads with their two licences (blueprint 6.5).
- The "page not found" page asks not to be indexed.
- `GOOGLE_SITE_VERIFICATION` in pipeline/build_site.py holds the code from Google Search
  Console. It is empty until the owner has one.
- Google reads robots.txt, and shows a site's own name and icon, only at the top of a host.
  Ours is one folder down on github.io, so those need a domain of our own. The sitemap has to
  be submitted in Search Console by hand, once.
- Read on 1 January 2027: Google's pages on
  [titles](https://developers.google.com/search/docs/appearance/title-link),
  [descriptions](https://developers.google.com/search/docs/appearance/snippet),
  [sitemaps](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap),
  [breadcrumbs](https://developers.google.com/search/docs/appearance/structured-data/breadcrumb),
  [datasets](https://developers.google.com/search/docs/appearance/structured-data/dataset),
  [site names](https://developers.google.com/search/docs/appearance/site-names) and
  [verification](https://support.google.com/webmasters/answer/9008080).
- Next: add the owner's code, then the owner presses Verify and submits the sitemap.

## 2026-12-30: first night run that skips what was read by hand

- The run of 29 December finished: 1,200 pages, 397 applications read (321 the night
  before) and 1,588 skipped. None was opened again only because it had been read by hand.
  Four read by hand were opened, all because PlanIt had listed them again.
- No documents were lost: 489 PDFs read, 2 could not be read, none left waiting.
- The keyword searches used 93 pages of results. They should need about 36 from the next
  run, because all of them have now been walked to their last page.
- Baring Street riverside walkway, Mayfield: the agreement for the new permission shows who
  owns the site. It has no terms on public access.
- Manchester New Square: added the management plan the council approved in August 2020.

## 2026-12-29 (morning): what the missed documents said

- Read 651 of the documents the nightly runs had missed: 457 picked from the runs of 21 to
  27 December and 194 left over on 28 December. 19 could not be read. The rest are mostly
  drawings and were left.
- No new place where a document requires public access was found.
- Added the open space at The Ironworks, Crabtree Lane, Openshaw (142609/FO/2025), which is
  being built. Its agreement has no terms on public access.
- Shared routes at Furness Quay: added the first agreement for the site, of 25 August 2017,
  which asked for the same free public access as the 2026 one.
- Looked at and not added: Hilton Lane, Worsley (19/73971/FUL). Its open space is
  allotments on land the council keeps.
- The document reader no longer lists the application form question about whether the site
  can be seen from a public road. It made up 71 of 1,689 passages.
- Next: check the log of the 29 December run for "waiting for the next run".

## 2026-12-29 (early): nightly finder skips what was read by hand, and loses no documents

- The owner asked whether the runs can skip applications already read. They already skipped
  everything an earlier run had read (1,401 skipped on 27 December), but not applications
  read by hand: 19 to 41 of those a night were opened again in the runs of 25 to 27
  December, 6% to 14% of each run's pages.
- Now also skipped: applications a space file cites, and the references in
  leads/already-read.csv (read by hand and not used). An application that was undecided when
  read is opened again once the results show it has been decided.
- Fewer empty searches: a keyword search that has reached its last page stops at the first
  page with nothing new for the next 14 days.
- Tried on both live registers. Long date windows for older applications would have saved
  more pages, but the registers silently list fewer results for them, so the walk back
  keeps to one year at a time (docs/research/council-registers.md).
- Found and fixed: files flagged beyond the reader's nightly limit were reported as "left
  for another run" but never read, because their applications were then skipped. They now
  wait in a queue between runs. 1,893 files were missed this way in the seven runs to
  27 December, mostly landscape drawings, with 235 decision notices among them.
- The reader now stops after 90 minutes or 700 files instead of 250 files, and plans about
  building works, waste, traffic or planting are no longer flagged.
- Next: read the missed decision notices and management plans, and check the first run's
  log for "waiting for the next run". Decision letters saved as Word files are still not read.

## 2026-12-26 (early): leads from the 25 December night run

- First run with the new keywords and the recent decisions search: the recent searches
  used 45 pages; the keyword searches used the rest of the 1,200, so the older
  applications search did not start yet.
- Added Station South open space, Levenshulme, and Field of Os Pocket Park, Chorlton.
- Notes: docs/research/nightly-leads-2026-12-26.md.

## 2026-12-25 (morning): nightly finder walks back through older applications

- Found that both registers' searches list only the newest 250 results, so older
  applications for a keyword were never reached.
- The register finder now, after its other searches, searches each keyword one year of
  valid dates at a time, walking back to 1 October 2005, halving any window that fills the
  250. Where each keyword has got to is saved, so each night carries on further back with
  the spare pages (settings backfill_from and backfill_window_days).
- Tested live on the Manchester register with a short page limit.
- Next: check the nightly logs for "older applications" lines and how far back each night
  gets.

## 2026-12-25 (morning): nightly finder reads recent decisions first

- Both registers' advanced search can limit a search to applications decided since a date,
  and keeps the search in its address. The register finder now builds that address for
  each keyword, for decisions in the last 14 days, before its usual searches (setting
  recent_days in leads/config.yaml). Applications read before their decision are read
  again once decided. Notes in docs/research/council-registers.md.
- Tested live on the Manchester register with one keyword and a 10 page limit.
- Next: check the first nightly run's log for the "recent decisions" lines.

## 2026-12-25 (morning): more search words for the nightly register finder

- The 24 December run finished every search by 23:15 with about 500 of its 1,200 pages
  unused. Several searches had reached their last results page, and 728 applications
  were skipped as already read.
- Added seven search words that found spaces in the register searches done by hand:
  pocket park, walkway, community garden, community space, play equipment, landscape
  management and environmental improvements.
- Next: check whether either register can limit a search by date, so each night can look
  at new applications first.

## 2026-12-25 (early): leads from the 24 December night run

- Read the leads from the night run (694 pages, 211 applications, 239 documents). Nothing
  new to add: the sites were already listed, refused or only had paving around buildings.
- Notes: docs/research/nightly-leads-2026-12-25.md.

## 2026-12-24 (late): more of the Manchester planning register, part 3

- New: the courtyard planned at Boulton House (city centre) and the open space at Paxton
  Place (Beswick).
- Added facts from planning documents: Mulberry Square, the square by the cathedral and the
  river, River Street at First Street, Sadler's Yard, Cutting Room Square, the Birley campus
  gardens, Medlock Square and MIX Manchester.

Next: the saved list of Manchester leads is finished. Undecided applications can be read
again once the council decides them.

## 2026-12-24 (late): more of the Manchester planning register, part 2

- New: the Green Quarter open space (Cheetham Hill), Goulden Street courtyard (New Cross,
  gates shut outside 8am to 8pm), River Street and its paths at First Street, and the
  planned canal link at Brunswick Mill (Ancoats).
- Corrected: the Baring Street riverside walkway belongs to the office scheme called The
  Poulton, not to The Republic, so it shows as approved, not under construction. It also has
  the new permission of 16 December 2026.

Next: the last saved leads for Manchester.

## 2026-12-24 (night): seven Salford spaces show why people can use them

- Public highway, from the council's adopted highways map: Timekeepers Square, the street at
  Greengate (not the square) and about a third of the Ordsall Chord riverside.
- Lease or licence, from a note on the same map: the footpaths at the Trinity Bridge
  riverside. The agreement behind the note was not found.
- Public land, which is not a legal reason, from the council's property map: Cathedral
  Gardens, The Lowry Plaza and the Quayside MediaCity walkway.
- Each page says how much of the space the reason covers.

Next: nothing waiting on these seven.

## 2026-12-24 (night): missing facts for Salford, part 3

- The last 41 Salford spaces were researched: the Crescent and Pendleton, the north and the
  west of the city. 28 pages changed. For the other 13, nothing new could be shown.
- Six now show as open and one as partly open, with a source for each. Salford Rise and the
  Walkden boulevard now show as under construction.
- The open space east of Boothstown went back from approved to proposed. News reports said it
  was approved, but the council's register does not show a decision yet.
- 13 more show the kind of owner. No owner is named.
- Every Salford space has now been through this pass once.

Next: nothing planned for Salford facts. Many hours, rules and step-free facts need a visit.

## 2026-12-24 (night): 36 Manchester planning records read, 14 pages filled in

- The last 36 planning applications linked to Manchester spaces were read. 14 pages have
  something new. The rest added nothing to what the pages already say.
- New on those pages: seats, planting, lights, play and events (13 pages), notes about
  step-free routes (6), who looks after the space (3) and an owner type (1).
- No planning condition was found that itself requires public access, so no legal basis
  has changed.

Next: 44 Manchester spaces still have no source that says whether they are open.

## 2026-12-24 (evening): missing facts for Salford, part 2

- 25 more Salford spaces were researched: New Bailey, Chapel Street, Greengate, MediaCity,
  Ordsall and Middlewood.
- 10 now show as open, with a source for each. One went from proposed to approved: the linear
  park at Upper Wharf Street, approved on 30 April 2026.
- 13 more show the kind of owner. No owner is named.
- Seven step-free entries that rested only on plans now say so in a note instead.
- Facts that could not be found are left blank, and the page lists them.

Next: the last 41 Salford spaces, in the Crescent, the north and the west of the city.

## 2026-12-24 (afternoon): one square, one entry, and six better points

- The square between the Leonardo Hotel, Victoria House and The Castings had three entries.
  They are now one, Portugal Street East square, with the sources from all three.
- Every other pair of spaces within 70 metres of each other, or sharing an outline shape,
  was compared. All are different places, so they stay separate.
- Six points that were only rough are now on or beside the space: Riverbank View (which
  also has an outline), Burgess Farm and the Whitehead landfill in Salford, the former Shaw
  Distribution Centre and Rosary Road in Oldham, and Trub Farm in Rochdale.
- 25 points are still rough. Most are plans that do not yet show where the space will be.
- All 337 spaces now say how good their map point is, and 168 have an outline.

Next: nothing left on locations. New spaces need a point quality and an outline when added.

## 2026-12-24 (afternoon): "What is there" put back on seven Manchester pages

- A merge earlier today dropped the list of what is there from seven Manchester spaces: All
  Saints Park, Angel Square, Castlefield Viaduct, Crown Square, Gorton public square,
  Mayfield Park and Square Gardens. The lists are back, word for word.
- Gorton public square again gives the council's 2025 report on level and ramped access.
- The High Street courtyard page again says that whether building work has started was not
  checked.
- Every Manchester file was compared before and after that day's merges. Nothing else was
  lost by accident.

Next: nothing left over from this fix.

## 2026-12-24 (afternoon): map points and outlines, the other councils

- Every space file but one now says how good its map point is. The last one is a duplicate
  that will be joined to another entry next.
- The other eight councils: 15 points are on the space itself, 24 are beside it
  or on its site, and 12 are only rough.
- 11 more spaces have an outline, one per named square, street, lake or promenade where
  OpenStreetMap maps the ground. Two are approximate.
- Where nothing is built yet, the point sits on the site itself, not on a nearby street.
- Piccadilly Gardens: the point moved from its postcode centre onto the gardens.

Next: duplicate entries (done, see above).

## 2026-12-24 (evening): access basis for Trub Farm

- The planned open space at Trub Farm, Rochdale, now shows a planning obligation as its
  access basis. The source is the signed section 106 agreement of 28 May 2026, clause 7.3.
- Its page gives the closures that the agreement allows. The agreement gives no opening
  hours, so none are shown. Its status stays "approved".

## 2026-12-24 (afternoon): map points and outlines, Salford

- 100 Salford space files now say how good their map point is. Of all 111 Salford spaces,
  58 points are on the space itself, 44 are beside it and 9 are only rough.
- 45 more Salford spaces have an outline, 16 of them approximate. The shapes are made only
  from OpenStreetMap features. Aerial photographs and planning drawings were looked at to
  understand where a space starts and stops, not copied.
- Many points moved from a nearby street or postcode centre onto the space itself.
- MediaCity: the Piazza, the park and the dock terrace now each have their own shape and no
  longer overlap.

Next: the other councils, the last of Manchester, then duplicate entries.

## 2026-12-24 (afternoon): two Manchester spaces show a planning condition

- Cavendish Street and Ormond Street, All Saints campus: condition 25 of the permission of
  2 June 2021 (128485/FO/2020), which keeps the routes open to the public for good.
- The courtyard planned at 20 to 36 High Street: condition 7(e) of the permission of
  2 October 2020 (121375/FO/2018), which asks for the hours when it would be open.

Next: the hours for the High Street courtyard, which have not been found.

## 2026-12-24 (afternoon): two access bases, Salford

- Ashtons Field: planning obligation, from the 2004 section 106 agreement (Schedule 2,
  paragraph 6). The management plan it asks for was not found.
- Bexley Square: public highway, from the adopted highways layer of the council's highway
  status map.

Next: the other 66 Salford spaces.

## 2026-12-24 (afternoon): missing facts for Salford, part 1

- 44 Salford space files filled in from planning documents, the council's own public maps
  and recent web pages: all of Salford Quays, and part of New Bailey, Greengate, MediaCity,
  Ordsall and north Salford. They now say more about whether each space is open or built,
  the type of owner, who looks after it, step-free access, visitor rules and what is there.
- Four spaces are shown as public land, from the council's land and property map: New
  Bailey Square, the Salford Quays promenades, Mariners Canal and the pocket park planned at
  Springfield Lane.
- Closures now have their own line in every file that had them mixed in with the hours.
- Two entries removed because each described the same place as another: the Cotton Quay
  promenade (see Waterfront Quay) and the Trinity Way garden (see Stanley Street, Plot A1).

Next: the other 66 Salford spaces, mostly the Crescent, north and west Salford.

## 2026-12-24 (afternoon): access basis for Woodford Garden Village extension

- The planned open space at the Woodford Garden Village extension, Stockport, now shows a
  planning obligation as its access basis. The source is the signed section 106 agreement
  of 13 February 2026, Schedule 4, paragraphs 1 to 3.
- The agreement gives no opening hours, so none are shown. The space is not built yet.

## 2026-12-24 (afternoon): missing facts for the other eight councils, part 3

- The last 11 spaces filled in from committee reports, planning documents, council pages
  and Companies House: Oldham (5), Rochdale (2), Tameside (3) and Bolton (1). All 51 spaces
  in these eight councils have now been through this check.
- Dovestone Reservoir and St Petersfield are now shown as open, Shaw Distribution Centre as
  under construction and Rosary Road as approved.
- Nine of the 11 now show a known or likely owner type. Broadway Green and Godley Green stay unknown:
  one is passing to a management company and the other has several owners.
- No access basis was added in this part.

## 2026-12-24 (afternoon): missing facts for Manchester, part 3

- 17 Manchester space files improved from planning documents read overnight: who owns or
  looks after the space, step-free routes and what the plans say about opening.
- One new space: the streets beside All Saints Park that were laid out for walking.
- Managers are now given as a kind of organisation where naming one could point to the
  owner.
- No new access basis in this part.
- Next: 36 planning records are still unread, and 45 Manchester spaces still have an
  unknown status.

## 2026-12-24 (afternoon): missing facts for the other eight councils, part 2

- 16 spaces in Stockport and Bury brought up to date from council reports, planning
  inquiry files, developers' pages and news. All nine Stockport spaces are done, and seven
  of the nine in Bury.
- Status changes: Stockport Exchange square, the Weir Mill squares and The Rock are open;
  the open space at Holcombe Mill is being built; Jacksons Lane and the Prestwich village
  square have permission.
- No new access basis in this part. Several planning agreements could not be found.
- Next: Oldham, Rochdale and Tameside, one space in Bolton, two in Bury, and the leads
  left off the map.

## 2026-12-24 (afternoon): pages that never pair with old files

- After an update, a browser could show the new page with styles it had kept from the page
  before (GitHub Pages lets browsers keep files for ten minutes). The "Near me" button then
  sat above the map. The build now puts a fingerprint of the files' contents on the address
  of every style, script and data file a page loads, so a new page asks for new files.
- The map's credit line can be read on the dark map.

## 2026-12-24 (afternoon): "What is there" without the repeats

- On a space's page, what is there is a short list. A label is left out when the words
  after it already say it, and a source that covers the whole list is cited once.

## 2026-12-24 (afternoon): "Near me", and buildings drawn flat

- A "Near me" button on the map shows where you are and lists the nearest spaces first, with
  distances. The position is used only in the page and is kept out of the address (ADR
  0015). The privacy notice explains it.
- Buildings on the light map are drawn flat, so the squares and lanes between them show.

Next: a fresh look at the pages once the missing facts are in.

## 2026-12-24 (afternoon): what proves each answer

- On a space's page, "What keeps it open" now cites only the documents that can prove it.
  Before, it also cited every source used for the hours and closures.
- A source that is a web page is called "Web page" instead of "Other", and a planning
  reference that is already in a document's title is not repeated.

Next: other ways of showing the map, kept as pictures to choose from.

## 2026-12-24 (morning): places and outlines, Manchester part 2

The rest of the Manchester spaces, and four in Oldham and Rochdale, were checked against
their sources, OpenStreetMap and aerial photographs (looked at only, never copied).
- 107 spaces now say how good their point is: 38 in the space, 55 nearby and 14 rough.
- 38 spaces gained an outline. 25 are shapes already mapped in OpenStreetMap. 13 were
  worked out from the mapped buildings, water and streets around the space, and are
  marked approximate.
- Several points moved off a nearby street or postcode centre and onto the space or its
  site.
- Next: Salford, the other councils, and entries that describe the same place twice.

## 2026-12-24 (morning): missing facts for Manchester, part 2

- 91 more Manchester space files filled in the same way: the Northern Quarter,
  Ancoats, New Islington, north, east and south Manchester, and the rest of the
  universities, Castlefield and First Street.
- Where a page was looked for and not found, the summary now says so instead of "not
  checked".
- Step-free notes say where the claim comes from and whether it is a plan. Kinds of opening
  hours, and what a visitor would find there, are filled in for some of them.
- No new access basis in this part.

Next: planning documents still in the queue (management plans, hours and owners), then a
second look at what is still missing.

## 2026-12-24: missing facts for the other eight councils, part 1

- 21 spaces in Wigan, Trafford and Bolton brought up to date from council pages, the
  councils' own public maps, company filings and news: whether each is open, being built or
  only planned, the type of owner and who looks after it.
- The councils' public maps of adopted roads and council land are read for one fact at a
  time. They are now listed in DATA_LICENCES.md, with Companies House.
- Facts already found for all 51 spaces (seats, play areas, water, kinds of place) added.

Next: Stockport, Bury, Oldham, Rochdale and Tameside, then the leads left off the map.

## 2026-12-24 (early): missing facts for Manchester, part 1

- 74 Manchester space files filled in from planning documents and recent web pages: whether
  the space is open or built, the type of owner, who looks after it, hours and closures,
  step-free access and visitor rules. Areas: Piccadilly, Mayfield, First Street, St John's,
  Castlefield, Spinningfields, the city centre squares, NOMA, Oxford Road and the
  universities.
- One new access basis from a planning document: the riverside walkway approved on
  Blackfriars Street (condition 8(h) of 132088/FO/2021). It is not built yet.
- Two entries removed: a First Street square from a 2016 scheme that was replaced and never
  built, and a second entry for the two squares approved at Upper Brook Street.
- Pall Mall Court piazza now has its new name, Pollen Square.

Next: the same for the Northern Quarter, Ancoats and north, east and south Manchester.

## 2026-12-24: places and outlines, Manchester part 1

- Checked where 33 Manchester spaces are against OpenStreetMap and aerial photographs.
  18 now have an outline (8 of them approximate) and 15 have a point close by, on or next
  to the right site.
- The first line outlines are in, for steps and a riverside walkway.

Next: the rest of Manchester, then Salford and the other eight councils.

## 2026-12-24 (morning): leads from the 23 December night run

- Read the leads from the night run (834 pages, 321 applications, 250 documents).
- One Port Street garden: added the 2025 landscaping change and public realm approval.
- Added the open space and play areas at the former Brackley Golf Club, Little Hulton.
- Notes: docs/research/nightly-leads-2026-12-24.md. Access basis of both is not yet
  confirmed.

## 2026-12-23 (night): ready-made outlines, and room for approximate ones

- 41 more spaces now have an outline: parks and squares that OpenStreetMap maps as one
  area. That makes 56 of 341.
- The data can now hold an approximate outline (worked out from the buildings, water,
  streets and paths around a space), an outline that is a line (for routes) and how exact
  a point is (exact, nearby or rough). ADR 0008 says how.

Next: go through every other space, move its point onto the space where it can be found,
and draw an approximate outline.

## 2026-12-24 (morning): a second look on small screens and in high contrast

- The filters sit in two columns, so the whole panel fits a phone screen, and end with a
  button that goes to the spaces found.
- On a small map the key and zoom buttons are put away while a card lies over them.
- In high contrast mode the chosen quick filter can be read again.
- A search on the list of all spaces shows its six best matches on top, and the numbers
  beside the areas follow the search.

Next: other ways of showing the site, saved as pictures to choose from.

## 2026-12-24 (early): where each space is, in words

- Each space's page says the nearest postcode, its ward and the nearest tram stop, railway
  station or bus stop, and the search finds spaces by them. They come from postcodes.io and
  NaPTAN, both open data, through `pipeline/places.py`.
- An entry is left out when the point has moved since it was looked up, so run
  `uv run python -m pipeline.places --changed` after moving points.

- The about page explains every label and a few planning words, and counts how many spaces
  have each fact. Council pages start with links to their parts.
- The map page no longer jumps while it loads: the search, the counts and the first spaces of
  the list are in the page from the start.

Next: a second look at every page, by keyboard, in high contrast and on small screens.

## 2026-12-24 (early): space pages that answer first

- Space pages start with the answers a visitor wants, each with the number of its source.
  What is not known is one line. Links open the space on the map, in Google Maps or in
  OpenStreetMap, and up to four spaces close by are listed (ADR 0013).
- Rules for a whole council area live once in the council's file. Salford has two (dogs and
  alcohol).
- New optional fields: a kind of opening hours, step-free notes with a source, and what is
  there (seats, play area and so on), with filters that appear once spaces have them. New
  kinds of space: community garden, waterside, and woodland or nature site.

Next: where a space is in words (nearest postcode and stop), then the about page.

## 2026-12-24 (morning): what OpenStreetMap shows inside each outline

- A space with an outline now has a line, "On OpenStreetMap", for what volunteers have mapped
  there: lit or paved paths, steps, benches, toilets, play areas, cycle parking and art. 89
  spaces have one so far (ADR 0014).
- It is OpenStreetMap data under the ODbL, in `data/osm-details.json` and
  `osm-geometry.geojson`, never in our own facts or their downloads.

Next: run `uv run python -m pipeline.osm_details --changed` whenever outlines are added.

## 2026-12-24 (early): tidier summaries, and what is there

- 228 Manchester and Salford spaces: summaries no longer repeat that something is not known,
  because each page now lists that once.
- Added from sources already cited: what is there (seats, play areas, planting, water and so
  on), what a document says about step-free access, and a kind of opening hours. Notes say
  when a fact comes from a plan and was not checked on site.
- Woods, nature reserves, community gardens and waterside places now have their own kind.
- A step-free note now shows even when the answer itself is not known.
- Later the same day: the last six pages that still needed it (four in Salford, one in
  Manchester and one in Wigan).

Next: nothing left from this pass.

## 2026-12-24 (early): a map page and lists for hundreds of spaces

- Map page: dots that become symbols and names, a list beside the map that follows it, a card
  for the chosen space, search with matches, quick filters with counts, and a map that moves
  to what a search or filter finds (ADR 0012).
- List of all spaces and council pages: shorter rows, two columns on wide screens, links to
  each area. The list is 42% shorter on a phone.
- New symbol fill for "not known if open". Lines for routes. Names from zoom 15.
- Browser tests cover the new behaviour, and axe also runs with the key, the filters and a
  card open, in both themes.

Next: space pages with known facts first, then rules that cover a whole council area.

## 2026-12-23 (midday): first spaces in the other eight Greater Manchester councils

- Added council files for Bolton, Bury, Oldham, Rochdale, Stockport, Tameside, Trafford and
  Wigan. They hold no register or section 106 addresses, so no search runs for them, and a
  test checks this.
- Added 51 spaces there from published reports, planning documents and web pages: Bolton 7,
  Bury 9, Oldham 5, Rochdale 3, Stockport 9, Tameside 3, Trafford 9 and Wigan 6. Many are
  planned, not built.
- The access basis is "Not yet confirmed" for all of them, and most points are a rough guide.
- The site, README and issue form now say Greater Manchester.

Next: read signed agreements for the strongest ones, such as Spen Moor and Mirrlees Fields,
if they can be found online.

## 2026-12-23 (late morning): access basis for three Salford routes

- New Bridge Street walkways and One Greengate footpath now show a planning obligation;
  the Blue walkway and pocket park (MediaCity) shows a planning condition.
- Each page names the clause and says what is still not known about opening.

## 2026-12-23 (late morning): Great Northern Square access basis

- Great Northern Square now shows its access basis as a planning obligation: clause 13 of
  the 1996 section 106 agreement for 048574/FO/CITY3/95 keeps the Civic Square as public
  open space unless the council approves otherwise. Whether a later agreement changed it
  was not checked.

## 2026-12-23 (mid-morning): Salford updates from signed agreements

- Springfield Lane riverside park: added the August 2025 section 106 agreement and the
  permission. The park must be finished before the homes are lived in.
- Middlewood Locks canalside: added the 2014 agreement on how the public realm is managed.
- The access basis of both is still not yet confirmed.

## 2026-12-23 (morning): spaces found on the web, sixteenth batch

Done:
- Three more Salford spaces: Bridgewater Park and the Bridgewater Canal towpath, both named
  as private land in a 2010 plan made for the council, and the open space planned east of
  Boothstown.
- One more Manchester space: the public spaces planned at the airport campus.
- Access basis is "Not yet confirmed" for all of them.
- Larger housing estates were checked. Most were already listed.

Next: the council register searches, which have most of the evidence for access.

## 2026-12-23 (later that morning): Salford spaces from the council's register, sixth batch

- Added four spaces: the canalside walkway and pocket park at Blue (MediaCity), the One
  Greengate riverside footpath, the riverside and link walkways approved at New Bridge
  Street, and the Whitehead restored landfill at Boothstown.
- Their access basis is not yet confirmed. The documents that describe public access are
  linked from each page.

## 2026-12-23 (morning): spaces found on the web, fifteenth batch

Done:
- Six more spaces, found on architects' and developers' project pages. Salford: a planned
  promenade at Cotton Quay, and the play park and green space at Riverbank View. Manchester:
  Islington Wharf canalside, New Victoria, the public route at Viadux, and the space by
  Ancoats Mobility Hub.
- Two entries covered the same LIVIA woodland. They are now one, with both sets of sources.
- Access basis is "Not yet confirmed" for all of them.

Next: larger housing estates in both cities.

## 2026-12-23 (morning): Manchester spaces from the council's register

Done:
- Added 55 Manchester spaces and improved 21, from planning permissions, approvals of details,
  management plans and planning agreements on the council's register.
- The largest groups are city centre squares and walkways, riverside and canalside routes,
  and estate squares and community gardens on housing trust land.
- Access basis added, each with its clause: Gorton Curve path (planning obligation),
  Mayfield Park and the Rochdale Canal undercroft (planning condition). It stays "Not yet
  confirmed" for the others.

Next: the rest of the housing estate schemes, and older city centre permissions.

## 2026-12-23 (morning): Salford spaces from the council's register, fifth batch

- Added Theatre Square (Pendleton), LIVIA community woodland (Pendlebury and Clifton) and
  the temporary Winders Way community space. Access basis not yet confirmed for them.
- Salford Rise: progress noted from a 2026 council report.

Next: the signed agreements of large schemes since 2004, for public access terms.

## 2026-12-23 (morning): spaces found on the web, fourteenth batch

Done:
- Seven more spaces, mostly nature reserves and woods run by charities or Forestry England.
  Salford: Cadishead and Little Woolden Moss, New Moss Wood, Silverdale and Clifton Hill, and
  Forest Bank. Manchester: Moston Vale, Moston Fairway and Platt Fields Market Garden.
- Access basis is "Not yet confirmed" for all of them.

Next: larger housing estates and developer pages in west Salford.

## 2026-12-23 (morning): spaces found on the web, thirteenth batch

Done:
- Six more Manchester spaces. Three are in Castlefield: Castlefield Bowl, Catalan Square
  and planned public space at Castlefield House. The others are the Tootal
  Buildings courtyard, and plans at Charles Street and Ellesmere Street.
- Access basis is "Not yet confirmed" for all of them.

Next: health and district centre sites.

## 2026-12-23 (morning): Salford spaces from the council's register, fourth batch

- Ten Salford spaces now show a planning agreement as the access basis, each with its
  clause: Derwent Street walkway and riverside link, Collier Square, Bankside Boulevard,
  Soapworks routes and park, St Clement's Drive route, Gorton Street route, Furness Quay
  and Wilburn Basin.
- Added: the canalside walkway at The Moorings (Worsley) and Ashtons Field (Little Hulton).
  Access basis not yet confirmed for them.
- Cleavley Community Forest Garden: owner type and permitted hours from the planning
  documents.
- Updated Wilburn Basin (2015 agreement), Riverside Place (December 2026 landscape
  statement) and West Riverside, which now includes the New Bailey Street riverside walk
  that had a second entry.

Next: follow-up decisions on how riverside walks and squares are managed.

## 2026-12-23 (morning): spaces found on the web, twelfth batch

Done:
- Eight more Salford spaces, read from the council's own plans for the river, Chapel Wharf,
  MediaCity and the old docks: the riverside spaces at Trinity Bridge, the Ordsall Chord
  footbridge, Waters Edge and South Bay, the waterfront promenades at Salford Quays, and
  planned spaces near Ordsall Hall, East Philip Street and in the MediaCity expansion.
- Access basis is "Not yet confirmed" for all of them.

Next: Manchester area plans that can be read, health and district centre sites.

## 2026-12-23 (morning): spaces found on the web, eleventh batch

Done:
- Twelve more spaces, from a sweep of local news sites and community garden pages.
  Manchester: Fallowfield Secret Garden, Chorlton Community Garden, the square by the
  Leonardo Hotel on Adair Street, and plans at Lever Street and 12 to 16 Piccadilly.
  Salford: Cleavley Community Forest Garden, the Islington Mill and Horsham Street gardens,
  the square at Little Hulton District Centre, and plans at Robert Hall Street, Pendlebury
  Road and Trinity Way.
- Access basis is "Not yet confirmed" for all of them.

Next: health, university and estate sites, then older leads.

## 2026-12-23 (morning): Salford spaces from the council's register, third batch

- Added from planning documents: routes at Gorton Street, Derwent Street and Furness Quay
  (each with a section 106 agreement that has public access terms), Stanley Street gateway
  (Plot A1), Walkden town centre boulevard, the village green at Hazelhurst Farm and the
  Barton Aqueduct Green Link. Access basis not yet confirmed for any of them.
- Added planning documents to Erie Basin, and the agreement's date to Crescent Innovation
  North.

Next: the last applications found by the register keyword sweep.

## 2026-12-23 (morning): spaces found on the web, tenth batch

Done:
- Twelve more spaces, mostly from a sweep of Place North West's articles that mention public
  space. Manchester: the Old Quadrangle, the Waterhouse Gardens avenue, and plans at Birley
  Fields, Parsonage, Phoenix Ironworks, One Medlock Street and Chain Road. Salford: the
  Local Blackfriars courtyard, the riverside walk by New Bailey Street, and plans at Upper
  Wharf Street, Blandford Road and the former Swinton Park golf course.
- Access basis is "Not yet confirmed" for all of them.

Next: the same sweep on other local news sites that allow it.

## 2026-12-23 (night): spaces found on the web, ninth batch

Done:
- Seven more spaces, mostly from architects' and landscape architects' project pages.
  Manchester: River Street Tower, the Engineering Campus events square, the Plant NOMA
  gardens and the Fishmarket square on High Street. Salford: the walkway through Anaconda
  Cut, the Slate Yard and the route to the river at Irwell Riverside.
- Access basis is "Not yet confirmed" for all of them.

Next: more designers' pages, estates and planned schemes.

## 2026-12-23 (night): spaces found on the web, eighth batch

Done:
- Thirteen more spaces. Manchester: Medlock Square, the Velopark, Beswick Hub, One Port
  Street, The Castings, and plans at Whitworth Street West, Holt Town and Mayfield. Salford: Castle Irwell, Kersal Wetlands, Bexley Square, Boothstown Marina
  and the planned Church Street Square in Eccles.
- The Glade of Light was added to the entry for the square by Manchester Cathedral.
- Landscape architects' project pages were the best source for this batch.
- Access basis is "Not yet confirmed" for all of them.

Next: more designers' pages, estates and planned schemes.

## 2026-12-23 (morning): Salford spaces from the council's register, second batch

- Added from planning documents: St Clement's Drive riverside route (two section 106
  agreements with public access terms), Crescent Innovation North, Burgess Farm nature
  parks and Clifton Hall Tip. Access basis not yet confirmed
  for any of them.
- Added planning documents to Middlewood Locks square and park, Oldfield Basin, West
  Riverside, Stanley Street and Castle Irwell.

Next: the rest of the applications found by the register keyword sweep.

## 2026-12-23 (early): Salford spaces from the council's register

- Added from Salford planning documents: Bankside Boulevard and Collier Square (Greengate),
  Chapel Wharf boulevard, St John's Place, Clarendon Park, Exchange Quay, Soapworks
  riverside park, MediaCity dock terrace and Michigan Walk. Access basis not yet confirmed for any of them.
- Joined the Weir site walkway entry into Adelphi Wharf: both are application 15/66520/FUL.
- Updated with planning documents: the Piazza at MediaCity, Derwent Street riverside
  walkway (its 2011 section 106 agreement is on the register), Soapworks, the Quayside
  walkway, Media Park and the riverside walk at Adelphi Wharf.

Next: more Salford leads (Middlewood Locks, Furness Quay, Regent Road, Castle Irwell).

## 2026-12-23: leads from the 23 December run

- Added the public space south of Dantzic Street, the Ducie Street to Rochdale Canal
  public realm and the Weir site riverside walkway; added the 1996 agreement to Great
  Northern Square. Notes in docs/research/nightly-leads-2026-12-23.md.

Next: Salford leads from the same run; the 23 December timer run.

## 2026-12-23 (night): spaces found on the web, seventh batch

Done:
- Seven more spaces. Salford: Mariner's Canal, Media Park at MediaCity, the riverside walk
  at Adelphi Wharf and the planned Copper Park. Manchester: the Art Garden at the
  Whitworth, the gardens at Gorton Monastery and the Firs Botanical Grounds (open days).
- Access basis is "Not yet confirmed" for all of them.

Next: more estates, planned schemes and older council papers.

## 2026-12-22 (night): spaces found on the web, sixth batch

Done:
- Seven more spaces. Salford: The Lowry Plaza, the Soapworks Green Link and Swinton Square.
  Manchester: Chorlton Square, the square outside Withington Library, Ryebank Fields
  (closed) and the former Stocktons site.
- The Lowry Plaza rests on a 2003 council report and minutes about a promise of public
  access. The signed deed was not found, so its access basis stays "Not yet confirmed".
- New sources for Cathedral Gardens and the pocket park beside the Marble Arch.
- Salford's older council papers (services.salford.gov.uk) can be read, and are a good
  source for more.

Next: search more of the older council papers, then estates and planned schemes.

## 2026-12-22 (night): spaces found on the web, fifth batch

Done:
- Eleven more spaces, mostly planned squares and parks. Manchester: Albert Bridge House,
  the Sister square, Vimto Park, Upper Brook Street, Red Bank, the Marble Arch and Electric
  Park. Salford: Gore Street, Oldfield Basin, Peru Street and Middlewood Locks.
- Access basis is "Not yet confirmed" for all of them.

Next: read the planning documents for these schemes, then more estates and places outside
the centre.

## 2026-12-22 (night): spaces found on the web, fourth batch

Done:
- Eight more spaces from news pages. Manchester: Kampus Garden, the Derek Jarman pocket
  park at the art gallery, Back Turner Street and a canal garden in Newton Heath. Salford:
  Mona Street, Bridgewater Community Garden, Springfield Lane and Salford Quays.
- One more source for Deansgate Square.
- Access basis is "Not yet confirmed" for all of them.

Next: more estates, places outside the centre and planned schemes.

## 2026-12-22 (night): Manchester register search, third batch

- Added Manchester New Square (114585/FO/2016), the approved riverside terrace by the
  Renaissance Hotel (132088/FO/2021) and the John Dalton Building public realm
  (125799/FO/2019). Added the approved Symphony Gardens at Circle Square
  (134288/FO/2022). Added the Gorton Curve path, part of
  the Fallowfield Loop (048674/FO/CENTL2/95). Access basis not yet confirmed for all
  five.

Next: more register leads and searches by phrase.

## 2026-12-22 (night): spaces found on the web, third batch

- Added in Manchester: University Green, Alan Gilbert Square, Whitworth Park, the Royal
  Exchange rooftop garden, the Civic square in Wythenshawe (under construction) and three
  planned spaces (Church Street car park, Moston Lane, Water Street).
- Added in Salford: Blue Peter Garden, Embankment West Square, New Bailey Square, the
  University of Salford growing space and the planned Riverside Place in Ordsall.
- Also added in Manchester: Pigeon Triangle, the square by Crusader Mill, the planned
  pocket parks at Ferrous, West Gorton Community Park, Hulme Community Garden Centre and
  The Garden at Leftbank. In Salford: the Hulton Square pocket park, Cathedral Gardens and
  Timekeepers Square.
- Access basis not yet confirmed for all of them.

Next: more web searches; planning documents for these spaces.

## 2026-12-22 (night): Manchester register search, second batch

- Added Spinningfields Square (080138/FO/2006/C1), the approved canal plaza at Manchester
  Digital Campus (141607/FO/2024) and the approved city park on Great Ancoats Street
  (141625/VO/2024). Access basis not yet confirmed for all three.
- Hardman Square: owner type now from an ownership certificate. Cotton Field Park: opening
  hours from a 2025 committee report. Barbirolli Square: 2022 documents added.

Next: First Street, Birley Fields and searches by phrase.

## 2026-12-22 (night): spaces found on the web, second batch

- Added seven more in Manchester from web pages: New Jackson Park, The Green at St John's,
  the Aviva Studios squares, St Catherine's Wood, Castlefield Viaduct (closed for
  maintenance), the Runway Visitor Park and the planned Village Green at North Manchester
  General Hospital.
- Access basis not yet confirmed for all of them.

Next: more web searches; planning documents for these spaces.

## 2026-12-22 (night): Manchester register search, first batch

- Added Barbirolli Square (108136/FO/2015/C1). Joined the two entries for Piccadilly Place
  into one, with the planning statement and design statement for 116842/FO/2017. Access
  basis not yet confirmed for either.

Next: Spinningfields Square, First Street and more leads from the register.

## 2026-12-22 (night): spaces found on the web, first batch

- Added ten spaces described as public space on pages published outside the planning
  registers (universities, estate managers, landscape architects, council news). In
  Manchester: All Saints Park, Mulberry Square, Brunswick Park, the Station Sanctuary
  garden, Cotton Field Park, New Islington Marina, Piccadilly Place, the Birley campus
  gardens and Abercrombie Square. In Salford: the approved Regent Park public park.
- Access basis not yet confirmed for all of them. The data licences page now covers this
  kind of source.

Next: more web searches; planning documents for these spaces.

## 2026-12-22 (evening): PlanIt search for the other eight councils

- "Find leads" has a new area input. Choosing Greater Manchester searches PlanIt for the
  eight councils other than Manchester and Salford (leads/config-greater-manchester.yaml).
  It runs only by hand, and reads no council register. The nightly run is unchanged.
- Leads only: no council or space has been added to the data or the site.

Next: read the results.

## 2026-12-22 (morning): Dyer Street link access basis

- The Dyer Street link now shows "planning obligation" from Schedule 3, paragraph 8.2 of
  the 2022 section 106 agreement for 20/76684/FUL, checked against the document.

Next: the 22 December timer run.

## 2026-12-22: leads from the 22 December run

- Added the Dyer Street link at Worrall Street, Salford (20/76684/FUL). Access basis not
  yet confirmed. Derwent Street (17/70156/FUL) and First Street Plot 10B on the watch
  list. Notes in docs/research/nightly-leads-2026-12-22.md.

Next: the 22 December timer run; the Dyer Street link's access clause.

## 2026-12-22: document reader skips stock wording

- The 22 December run (run by hand) read 1,200 register pages, 403 applications and 245
  documents in 3 hours 20 minutes. 40 of its 73 "public access" passages were stock
  wording, such as a contractor's phone number "in a publicly accessible location" or
  heritage records made "publicly accessible". They used up the 10 passages a file may
  list. The reader now leaves out sentences with such wording (leads/documents.py).

Next: the 22 December timer run.

## 2026-12-21 (night): leads from the 21 December run

- Read Portugal Street East (121467/FO/2018) and Great Jackson Street Plot F
  (132199/FO/2021); neither added. Notes in docs/research/nightly-leads-2026-12-21.md.

Next: the first run with the new finder settings (22 December); Crown Street park.

## 2026-12-21 (late): faster register requests

- The gap between council register pages is now at least 1 second (was 5), still one
  page at a time with stops on HTTP 429 or 503 and bot checks. Up to 1,200 pages and 250
  documents a night, inside the 150-minute time limit.

## 2026-12-21 (late): PlanIt leads now reach the register finder

- PlanIt's lead file leaves "reference" empty and gives the council's reference as "uid",
  so the register finder had not been looking up PlanIt's leads. It now falls back to
  "uid". On the 21 December run that adds 8 references (weak "management plan" matches
  still left out).

## 2026-12-21: register finder reaches further each night

- Found that each register search read only its first page of results (25 of, for
  example, 112), so nights repeated the same applications. The finder now pages through
  results, remembers where each search stopped and carries on the next night, and shuffles
  the order of keyword searches.
- It saves its results and state after every application and stops itself on a time limit
  (150 minutes) inside the job's limit (now 240 minutes), so a long run keeps its work.
- Gap between pages 5 seconds (the D7 minimum), up to 600 pages a night, up to 150
  documents read. Access wording is searched first.

Next: check the first night's run with these settings.

## 2026-12-21 (22:00): Great Jackson Street Plot F and the cathedral square

- Added the approved square at Great Jackson Street Plot F (132199/FO/2021, private owner
  in the section 106 agreement) and the council's public square by Manchester Cathedral
  (121341/VO/2018, likely council). Access basis not yet confirmed for either.
- Read, not added: Plot D, Great Jackson Street (137227/FO/2023, no distinct public square
  in the officer's report) and Spinningfields Square (132373/FO/2021 and PLA-2026-001671,
  which do not describe the square itself).

Next: Wilburn Basin (18/72083/DISCON), Jacksons Wharf (092018/FO/2009/C1).

## 2026-12-21 (late night): Square Gardens at First Street, Clippers Quay

- Added Square Gardens, First Street (125573/FO/2019 and 138831/FO/2023, likely private)
  and Clippers Quay public space and canalside (15/67396/REM, likely private). Access basis
  not yet confirmed for either.
- Added James Grigor Square, First Street (136157/FO/2023, likely private, access basis
  not yet confirmed).
- Added Tony Wilson Place, First Street (115937/FO/2017, private in 2017, access basis not
  yet confirmed).
- Derwent Street riverside walkway: added a 2021 report that names a section 106 agreement
  dated 16 August 2011 as the source of the public walkway. The agreement itself is not
  among the register files opened so far.
- Lowry Plaza and Exchange Quay: register searches gave no document about the open space.

Next: Catalan Square, Circle Square; the 2011 agreement.

## 2026-12-21 (night, later): MediaCity Piazza, Great Jackson Street, Derwent Street

- Added The Piazza at MediaCity (PA/2024/1662, owner type not yet known) and the approved
  public square at Great Jackson Street (137226/FO/2023, private owners named in the
  section 106 agreement). Access basis not yet confirmed for either.
- Read, not added: 138273/FO/2023 (New Quay Street offices, no distinct public space) and
  114723/FO/2016 (first phase of a riverside park at St John's; not known if it was built).

- Added Derwent Street riverside walkway, Salford (10/58558/FUL, likely private). Its
  decision letter refers to planning obligations on riverside access.

## 2026-12-21 (night): Crown Square, Potato Wharf, Middlewood Locks canalside

- Added three spaces from council documents: Crown Square (115836/FO/2017), Potato Wharf
  pocket park and riverside footpath (109335/FO/2015/C1, landscape plan approved under
  condition 27) and Middlewood Locks canalside (20/75275/REM). Access basis not yet
  confirmed for all three.

Next: MediaCity, Lowry Wharf riverside walkway and Great Jackson Street documents.

## 2026-12-21 (evening): Land Registry companies reader widened (PR 57)

- leads/ccod_fetch.py keeps every title in the Manchester and Salford districts, with or
  without a postcode, and leaves out owners' correspondence addresses.
- The "Find owners" workflow encrypts its results to an age public key given at the start,
  because artifacts of a public repository can be downloaded. Leads only.

Next: check places from the wider list against council documents.

## 2026-12-21: Greengate Park access basis

- Greengate Park now shows "planning obligation" (2022 section 106 agreement, Schedule 4,
  paragraph 1.2). Opening hours are in the approved management plan, not yet found.

## 2026-12-20 (night): Greengate Park from the 20 December nightly run

- Tonight's timer run worked (run 50680720936); notes in
  docs/research/nightly-leads-2026-12-20.md.
- Added Greengate Park, Salford (19/74465/HYBEIA), with its OpenStreetMap outline. Its
  section 106 agreements (2020, 2022) require the park to be finished and open to the
  public under an approved management plan before the first tower is occupied (2022
  agreement, Schedule 4 paragraph 1.2). Access basis shown as not yet confirmed until the
  owner checks the clause.

Next: find the approved Greengate Park management plan (opening hours); Collier Square once
built; the next nightly run.

## 2026-12-20: Land Registry companies download (branch claude/project-thread-o942zj)

- New leads/ccod_fetch.py and "Find owners" workflow (run by hand): downloads HM Land
  Registry's companies file with an API key, keeps M postcodes, leads only.
- New source kind land_registry: pages show HM Land Registry's attribution where its data
  was used.

## 2026-12-20 (evening, later): Rolling Street and West Riverside owners (branch claude/rolling-street-owner)

- Ownership certificates read for the last Salford applications: Rolling Street
  (certificate A, applicant company) and West Riverside (certificate B, owner given
  notice). Reader now also reads older forms that label each owner only "Name".
- Land Registry companies data moved to its own thread at the owner's request.

## 2026-12-20 (evening): owners from certificates and agreements (branch claude/ownership-reader-fixes)

- PR 46 merged. Ownership reader fixed: certificate B owners only from the owner labels
  (the form's agent and applicant details were being picked up), agreement parties with
  their roles, the local planning authority left out.
- Ran it on 18 applications. Deansgate Square and Hotspur Press now show an owner named
  in a document (docs/research/applicants-2026-12-20.md).

Waiting for the owner: the Land Registry companies file (free account). Title LA95958
(Hotspur Press) can be checked against it.

## 2026-12-20 (later): likely owners filled in, Land Registry companies reader (branch claude/ownership-finders-179776317120622)

- PR 45 merged (likely owner groups, ADR 0010 decided by the owner).
- Applicants read from the registers and cited documents for every space
  (docs/research/applicants-2026-12-20.md): 7 likely council, 10 likely private, the
  rest left not yet known with reasons. Officer reports (council_report) now count as a
  planning source for a likely owner.
- New leads/ccod.py: reads HM Land Registry's "UK companies that own property" file (the
  owner downloads it with a free account) and lists titles at postcodes near each space.
- Council land lists: Manchester's site shows a bot check to automated access, and
  Salford's transparency dataset has no file to download now. Not worked round.

Next: ownership certificates and section 106 parties in the document reader; run the
companies reader once the owner has the file.

## 2026-12-20: likely owner from the planning applicant (branch claude/project-thread-01qhke)

- The owner asked to rethink the map's owner colours, since owners are rarely confirmed
  without paying HM Land Registry, and to treat a non-council applicant as private.
- Free ownership sources checked: docs/research/free-ownership-sources-2026-12-20.md
  (HM Land Registry UK companies data, INSPIRE polygons, council land registers,
  ownership certificates, section 106 parties).
- Built ADR 0010 (decided): `ownership.how_known: applicant` gives a likely owner type,
  shown as "Likely private" (p) or "Likely council" (c) in their own colours; a document
  naming the owner still wins. Schema, map key, space page, downloads and tests updated.

The owner chose "confirmed and likely, kept apart" on 20 December 2026. Next: record
the applicant for each existing space from its planning documents.

## 2026-12-20 (later): Michigan Avenue (branch from main)

- Added Michigan Avenue turning circle and pedestrian link, Salford Quays (PA/2024/0864;
  condition 7 management plan discharged 20 October 2026), as an approved route. Owner and
  access basis not yet confirmed.
- Not added: land by Ashton Canal (128191/FO/2020), not started when last reported (2022).

Next: Red Bank public realm once decided; Viadux phase 2; 20-36 High Street; the next
nightly run.

## 2026-12-20: leads from the 18 and 19 December nightly runs (branch claude/project-thread-dk2pe5)

- Both timer runs worked. Notes in docs/research/nightly-leads-2026-12-19.md.
- Added Sadler's Yard and the New Century Hall link (124348/FO/2019, condition 23, later
  condition 22 of 132281/JO/2021), with its OpenStreetMap outline. Owner and access basis
  not yet confirmed. 22 Manchester spaces.
- Not added: Upper Wharf Street (street frontage only), Greengate phase 2 routes (highway
  works), St John's Cathedral piazza gates.
- The owner asked on 20 December that research carries on from lead to lead without
  stopping to ask, reporting progress.

Next: Red Bank public realm once decided; Michigan Avenue (15/66481/FUL, PA/2024/0864);
Viadux phase 2 and 20-36 High Street as before.

## 2026-12-18: leads from the 17 December nightly run (branch claude/project-thread-19gs2s)

- Confirmed the Cloudflare timer run of 17 December (run 50159073634) worked end to end:
  PlanIt 30 changed applications, register finder 41 applications, document reader 40
  PDFs. The 02:41 UTC backup run skipped, as it should. Notes in
  docs/research/nightly-leads-2026-12-18.md. Run artifacts can now be downloaded with
  `gh api repos/MCRDavid/UK-POPS/actions/artifacts/ID/zip`.
- Added Kampus square and Little David Street (115570/FO/2017; public realm maintenance
  strategy approved under condition 13) and Wilburn Basin riverside walkway (condition 16
  of 14/64851/FUL). Owner and access basis not yet confirmed.
- Added Hotspur Press public square as approved (138805/FO/2023, granted 29 October
  2026; its section 106 has no access terms). Lincoln Square now cites its 2018 public
  realm permission (120014/FO/2018) and the January 2026 decision on condition 6.
- Not added: 20-36 High Street courtyard (only early works so far), Churchill Way (not
  built; main application not reached), Cotton Quay (it is Waterfront Quay, listed).

Next: Viadux phase 2 once decided; 20-36 High Street once its courtyard strategy (condition
7(e)) is submitted; Churchill Way section 106 by opening the main application directly.

## 2026-12-18: map first, key on the map, more colour, list on its own page (branch claude/project-thread-smhvln)

- The owner asked for the map at the top, the key in a pop-out on the map, more colour
  than grey, and the list of all spaces on its own page. Done as ADR 0009: home page is
  now the map with filters under it; the list with the same filters is at `/spaces/`;
  coloured labels for access basis, owner and status; "not yet confirmed" is pink, not
  grey; hollow symbols tinted. Unit, browser, axe and Lighthouse tests pass.

Next: the owner to look at the live site after merge and say if the colours suit.

## 2026-12-17 (late): three more Manchester spaces (branch claude/project-thread-jxa5k3)

- New register searches. Added Albert Square, Deansgate Square and Ancoats Green, with
  OpenStreetMap outlines; owner and access basis not yet confirmed. 19 Manchester spaces.
- Viadux phase 2 has a new, unsigned section 106 agreement with no public access terms;
  worth checking once it is signed and the application is decided.
- Fetch outlines: dispatch one space at a time, since GitHub cancels a queued run when
  another is queued behind it.

Next: more name searches (for example Spinningfields, NOMA, First Street, Kampus by its
original permission); Viadux phase 2 once decided.

## 2026-12-17 (evening): four more Manchester spaces (branch claude/project-thread-jxa5k3, PR 33)

- Added Lincoln Square, Cutting Room Square, St Peter's Square and Symphony Park, owner and
  access basis not yet confirmed. A 2020 officer report says the City Council manages and
  maintains Cutting Room Square, so it is shown as manager. Outlines from OpenStreetMap for
  all four and for Pall Mall Court piazza. 16 Manchester spaces in all.
- Name searches now run one name at a time, since a stopped run keeps nothing.

Next: Kampus and the Lincoln Square permission 120014/FO/2018 by reference; Albert Square
(124918/VO/2019, named in the St Peter's Square report).

## 2026-12-17: three more Salford spaces from a wider search

- Register search for new Salford leads. Added Greengate public realm (2007), West
  Riverside public space, New Bailey Street (2011) and Chapman Square, Peel Park campus
  (2011). Owner and basis unknown. Notes in docs/research/salford-spaces-2026-12-17.md.
- Next: the searches the page limit cut off; 23/81788/FUL section 106 (March 2026).

## 2026-12-17: Waterfront Quay promenade confirmed

- Added the quayside promenade and ground-level routes at Waterfront Quay (PR 37). The
  owner then checked Schedule 3, paragraph 9.2 of the 2021 section 106 agreement on a
  decision card: access basis "planning obligation", open at all hours, temporary
  closures under paragraph 9.3.
- A register search for "Waterfront Quay" found no later agreement for Eastern Arrival
  Square, so it stays not yet confirmed. Next: search "Cotton Quay" (the development's
  name), or ask Salford's highways team about adoption (the owner's call).

## 2026-12-17: Waterfront Quay pocket park and play park confirmed (branch claude/waterfront-basis)

- The owner checked Schedule 3 of the 2021 section 106 agreement for 19/74411/HYBEIA on a
  decision card. The pocket park and the Barbadense roof top play park now show access
  basis "planning obligation", open in their management plan hours (paragraph 9.1), with
  temporary closures (9.3).
- Eastern Arrival Square stays "not yet confirmed": on the agreement's publicly
  accessible locations plan (Schedule 2, drawing PLZ053) it is hatched as an area whose
  delivery is subject to agreement with the council, not shaded as open at all hours.

Next: look for that later agreement or the Uplands Quarter landscape approvals on the
register; the quayside promenade, shaded as open at all hours on the same plan, could be
its own space under paragraph 9.2.

## 2026-12-17: Greengate walkway basis confirmed (branch claude/project-thread-t8fq1o)

- The owner checked condition 6 of 17/69573/FUL (as amended by OTH/2024/1872) on a
  decision card and confirmed it. Greengate riverside walkway now shows access basis
  "planning condition", open at all times once the walkway opens; status stays unknown.
- Still waiting for the owner: Schedule 3 of the Waterfront Quay section 106 agreement.

## 2026-12-17: first Salford spaces (branch claude/project-thread-t8fq1o)

- Picked 14 Salford leads from the PlanIt results of 13 December and looked each up on
  Salford's register, one at a time. Documents read in memory only; notes, links and
  dates in docs/research/salford-spaces-2026-12-17.md.
- Added eight Salford spaces: Greengate riverside walkway, Erie Basin dockside walkway,
  Salford Rise, Stanley Street public realm (New Bailey), Rolling Street (Middlewood
  Locks), and at Waterfront Quay (Salford Quays) Eastern Arrival Square, a pocket park
  and the Barbadense roof top play park. Every new one shows ownership
  and access basis as not yet confirmed.
- Two have access wording in a primary document, waiting for the owner's check before a
  basis goes live: condition 6 of 17/69573/FUL (Greengate walkway kept as a continuous
  public walkway at all times) and Schedule 3, paragraphs 8 to 10 of the 2021 section 106
  agreement for 19/74411/HYBEIA (Waterfront Quay; a scanned document read by OCR).
- Lesson: the register finder writes its files only at the end, so a run stopped by a
  time limit keeps nothing. Run one reference at a time for long lookups.

Next: the owner's check of the two clauses above; the Waterfront Quay Publicly
Accessible Locations Plan (a drawing in Schedule 2 of the agreement) to place its spaces;
the Wilburn Basin walkway outcome (18/72083/DISCON); outlines for Salford Rise and the
Greengate walkway once mapped in OpenStreetMap.

## 2026-12-17: filling gaps, two more Manchester spaces (branch claude/project-thread-jxa5k3)

- Newest leads were from the hand run of 15 December: every automatic Find leads run since
  then stopped at its guard, because a run the guard skipped also counted as a success.
  Fixed separately in PR 31.
- Hardman Square: no legal agreement flagged on 117430/FO/2017. The management strategy
  approved under its condition 2 names the Spinningfields Management Company as managing
  the external areas, so it is shown as the manager (as of 2017). Access basis and owner
  still not confirmed.
- Angel Square, Exchange Square, Piccadilly Gardens and Cathedral Gardens rechecked: no
  owner or access terms in the documents read.
- Added Pall Mall Court piazza (133879/FO/2022, 143486/JO/2025) and Great Northern Square
  (135565/FO/2022, undecided), both owner and basis not yet confirmed. Great Northern Square has
  its OpenStreetMap outline; for Pall Mall Court (way 449252459) Overpass answered 502
  twice, so it keeps its point for now. Notes in docs/research/gaps-and-spaces-2026-12-17.md.

Next: register name searches for Lincoln Square, Cutting Room Square, Symphony Park, St
Peter's Square and Kampus were cut short (the session restarted) and need rerunning;
Hardman Square still has no area in OpenStreetMap.

## 2026-12-17: nightly guard counted its own skipped runs (branch claude/project-thread-vn42zg)

- Found: a run the guard stops still ends "success", because its finder jobs are only
  skipped. The guard counted any successful run in the last 12 hours, so the GitHub
  schedule run 49810988049 (16 December, 13:44 UTC, outside the window, finders skipped)
  stopped the Cloudflare timer run 49906330208 that night. The newest real lead artifacts
  were from hand run 49424846001 (15 December). Checked with the GitHub API today.
- Fixed: the guard now asks GitHub for each recent run's jobs and counts the run only if
  the PlanIt or council register finder job ran and succeeded. If GitHub cannot list the
  jobs, the run does not count, so tonight's run goes ahead. Tests added; ADR 0005 updated.

Next: check that tonight's timer run (21:13 UTC) runs the finders.

## 2026-12-14: first outlines (branch claude/project-thread-06hx22, after PR 29)

- PR 29 (shaded outlines) merged with every check green.
- Exchange Square, Angel Square, Cathedral Gardens, Mayfield Park and Piccadilly Gardens
  now name their OpenStreetMap areas and have outlines, fetched with the "Fetch outlines"
  workflow and committed from its artifact. Piccadilly Gardens is mapped in OpenStreetMap
  as a construction site; its page says so.
- The fetcher now tries again (up to three times, waiting longer each time) when Overpass
  answers that it is busy.

Next: Hardman Square is mapped only as lines in OpenStreetMap, so it keeps its point; it
could be drawn on a visit or mapped in OpenStreetMap as an area first.

## 2026-12-14: shaded outlines on the map (branch claude/project-thread-06hx22)

- The owner asked for a space's area to be shaded wherever it is known. Built (ADR 0008):
  optional `location.outline` in space files, shapes in `data/outlines/`, checked by the
  validator; the map shades each outline in the owner's colour under its symbol (dashed
  edge when not open); clicking an area opens its summary; filters hide areas too; new
  download `spaces-outlines.geojson`; `has_outline` in the other downloads; space pages
  say where the outline came from.
- Outlines come from OpenStreetMap (ODbL) or are drawn after a visit, never from council
  plans (the validator refuses other source kinds).
- The OpenStreetMap editing API must not be used for reading (its policy, read today), and
  this cloud environment cannot reach Overpass. So outlines are fetched with a new "Fetch
  outlines" workflow run by hand. Notes in docs/research/outlines-2026-12-14.md.
- The deploy's list of files to check is now tested against a real build, so a renamed
  file fails CI instead of the deploy.

Next: run "Fetch outlines" on main for Exchange Square, Angel Square, Cathedral Gardens,
Mayfield Park and Piccadilly Gardens (mapped as areas), then commit the files. Hardman
Square is mapped only as lines, so it keeps its point.

## 2026-12-14: six more Manchester spaces (branch claude/project-thread-tujzvw, PR 28)

- Added Angel Square, Exchange Square, One St John's public realm (proposed), Hardman
  Square, Mayfield Park and Cathedral Gardens. Ten spaces in all. Every new one shows
  ownership and access basis as not yet confirmed: no document read names an owner or
  gives a legal right of access.
- The new cloud environment reaches both registers, postcodes.io and Nominatim, so the
  register finder ran here (references and a short name search) instead of waiting for
  the nightly run. Documents were read in memory only. Overpass was not reachable, so no
  outlines yet.
- Points now come from OpenStreetMap through Nominatim where a space is mapped (new row
  in DATA_LICENCES.md and on the data licences page). Notes in
  docs/research/first-spaces-2026-12-13.md.

Next: look for section 106 agreements or other documents naming owners and access terms
for these spaces; outlines from OpenStreetMap once Overpass or a data extract is reachable;
Salford spaces (the name search found none strong enough yet).

## 2026-12-13: map shows who owns each space (branch claude/project-thread-6oadqk)

The owner asked for council-owned spaces to show with their own colour and for unknown
ownership to show clearly. Done (ADR 0006, update): symbols keep their shape for what
keeps a space open and add a colour and letter for the owner group (private, council or
public body, partnership, charity or university, not yet confirmed); a "Who owns it"
filter; owner shown in the list, pages, map summary and downloads. Data and search
keywords stay with the research thread.

## 2026-12-13 (midnight): wider scope and keywords (branch claude/widen-scope)

- The owner checked condition 3 against the council's copy; PR 22 (first space) merged.
- Decision D9 (ADR 0007): list open spaces on public land too, with ownership shown or
  "Not yet confirmed". The map side (different pins) is with the task 6 work.
- Added Gorton public square, Piccadilly Gardens and All Saints library public realm, all
  unverified, with ownership and access basis not yet confirmed.
- Wider keywords for PlanIt, the registers and the document reader
  (docs/research/council-registers.md, "Keyword review").

Next: Angel Square and Exchange Square need a sourced location and the original
permissions; Salford has not been searched yet.

## 2026-12-13 (late): first real space (branch claude/first-spaces)

The owner asked to start publishing rather than wait for the nightly run.

Done:
- PlanIt fix (PR 17), document reader (PR 18) and OCR for scanned pages (PR 21).
- A hand run of Find leads read 36 Manchester applications and 40 flagged PDFs.
- First space: Manchester Business School terrace, basis "planning condition"
  (condition 3 of PLA-2026-000231). Level added to the schema as "unknown" where the
  sources do not say. Leads and reasons in docs/research/first-spaces-2026-12-13.md.

Needs the owner:
- Check condition 3 against the council's copy before this is merged (blueprint 5.3).
- Run 49171110080's log shows some names from PDF headers that the reader's filter missed.
  The owner chose on 13 December 2026 to keep the log (it expires on its own). The filter
  was strengthened in PR 23.

Later: polygons. Spaces are points for now. Because the dataset is ODbL, the same licence as
OpenStreetMap, OSM outlines of squares and plazas could be reused later with credit, where
an outline matches the space in the documents (needs checking per space).

## 2026-12-13: task 6, map, filters, space pages and downloads (branch claude/project-thread-6oadqk)

Done (ADR 0006):
- The build checks the data first and writes a page for each space and each council, the
  list of spaces on the home page and `/data/` with `spaces.geojson` and `spaces.csv`
  (ODbL 1.0, decision D1). Built from an unfinished draft on `claude/task6-draft`.
- Map symbols: four shapes and colours for the access basis groups, hollow and dashed for
  spaces not open now; a key in words. Selecting a symbol opens a dialog filled with
  `textContent`.
- Filters for council, access basis, level, status, free to enter and "Hide Customers
  only" (decision D3), plus a name search. They filter the list and the map together and
  live in the page address; nothing is stored.
- Three more fictional spaces and a second fictional council in the test fixtures.
- Browser tests for the filters, the address, the dialog and Escape, the map following
  the filters, and axe, storage and no-JavaScript checks on a space and a council page.

Left out: schema.org `Dataset` on `/data/` (would need an inline JSON-LD block, which the
tests refuse). OpenStreetMap outlines are designed in ADR 0006 but not built.

Next: real spaces from the research thread show on the map as they land; task 8 (About
page and glossary), task 9 (testing by hand).

## 2026-12-13: issue forms and corrections page (task 7, branch claude/project-thread-nx1yws)

Done:
- .github/ISSUE_TEMPLATE: "Correction", "Suggest a space" and "Privacy question" forms,
  each warning that issues are public and asking for no personal information, plus a
  "Something else" form (as in OEVM) so accessibility barriers and the SECURITY.md
  fallback still have a route now that blank issues are off. config.yml turns blank issues
  off and sends security problems and personal data to private vulnerability reporting.
- Labels correction, suggestion and privacy created on GitHub.
- /corrections/ page (in the footer of every page): who can ask, what helps, what happens,
  owners and managers, best-effort timing (aim 14 days, as the security page).
- The disclaimer, privacy and accessibility pages now link to the matching form.
- build_site.correction_link(page_url, name) gives the Correction form with the space
  filled in, for the space pages (task 6). Sources in docs/research/github-issue-forms.md.

Next: space pages use correction_link; check a filled-in link in a browser once one exists.

## 2026-12-13: nightly lead finders (branch claude/nightly-timer)

The owner asked for the finders to run on their own, using a Cloudflare timer as in OEVM.

Done:
- timer/: a Cloudflare Worker that starts "Find leads" at 21:13 UTC; GitHub's schedule as
  a backup; a first job that keeps automatic runs to PlanIt's overnight window and to one
  successful run a night (ADR 0005). The S106 reader now runs by hand only.
- Worker tests (npm test) run in CI.

Set up on 13 December 2026 (owner and Claude together in Chrome):
- Cloudflare Worker uk-pops-timer built from timer/ on main; build watch path timer/*.
- Cron trigger 13 21 * * * listed; first fire 21:13 UTC on 13 December 2026.
- The owner made a fine-grained GitHub token (UK-POPS only, Actions read and write) and
  saved it as the Worker secret GITHUB_DISPATCH_TOKEN. Its expiry date is the owner's to
  note; renew it before then.
- Test: the timer started run 49164633121 at 21:13 UTC. The check job worked and skipped
  the finders, as designed, because a run had already succeeded that evening.

Next: confirm the first full nightly run on 14 December, then read the flagged decision
notices and agreements, then task 5.

## 2026-12-13: council register lead finder (branch claude/register-probe)

The owner asked for lead finders that use the councils' own sites, because PlanIt does
not collect documents and downloading hundreds by hand is not practical.

Done:
- robots.txt on both registers allows all crawlers. A probe (leads/register_probe.py,
  "Probe council registers" workflow) showed both load in a headless browser with our
  honest User-Agent, with no bot check (docs/research/council-registers.md).
- leads/register.py: searches each register's quick search for keywords and for
  references from PlanIt's review queue, opens each application, lists its files and
  flags decision notices, legal agreements and management or public realm plans. 10
  seconds between pages, 150 pages a run, stops on a refusal or bot check. Remembers
  records read and references still to look up (Actions cache, never committed). Does not
  download documents.
- People's names (applicant, agent, officer) are removed before anything is logged or
  saved. One early probe log showed an applicant's name; the owner approved deleting it
  and it was deleted.
- Added to the "Find leads" workflow after PlanIt.

Next: download and read flagged documents (decision notices and agreements) to find
public access clauses, then task 5.

## 2026-12-13: lead finder progress log and repeat runs (branch claude/finder-progress)

Asked by the owner during the second "Find leads" run (run 49153207620, left running).

Done:
- The PlanIt finder logs every request: which search, page, results, how many are new or
  updated, leads so far, and an estimate of requests and minutes left.
- Repeat runs ask PlanIt only for applications whose council page changed since a search
  last finished (`different_start`). A state file (cache/planit-state.json, kept in the
  Actions cache, never committed) holds only application names, `last_different` and
  `n_documents`. The review queue lists new and updated applications only. A "fresh"
  option on the workflow searches everything again. GitHub removes a cache not used for 7
  days, after which a run searches everything again.
- The contact address is now read from the Actions secret `UKPOPS_CONTACT_EMAIL` (PR 12;
  the owner chose a secret so it is not shown to others).
- planning.data.gov.uk has no usable planning application data yet; no public API was
  found for the councils' own registers (docs/research/planit-api.md).

Next: review run 49153207620, then task 5.

## 2026-12-13: S106 reader reads whole agreements (branch claude/s106-records)

Done:
- The owner downloaded Manchester's schedule by hand (the council's site gave a bot
  check). Not committed.
- The S106 reader now splits a schedule into one record per agreement, with its ward,
  reference and status, instead of matching single lines. It found 129 agreements, 33 of
  them about public space. Notes in docs/research/manchester-s106-schedule.md.
- The schedule is dated 3 October 2023, so it may be out of date.

Decided by the owner:
- An S106 money and obligations tracker (all agreements, not only public spaces) is part
  of UK-POPS as a later phase: blueprint Phase 5 and docs/adr/0004.

Next: the owner re-runs "Find leads" (the contact email is now set), then task 5.

## 2026-12-13: first "Find leads" run and fixes (branch claude/finder-fixes)

First run (workflow run 49147765265, 13 December 2026):
- PlanIt: 541 Manchester applications found before PlanIt answered HTTP 429 after 13
  requests (5 seconds apart). Salford was not reached. PlanIt's FAQ, read the same day,
  asks for at least 60 seconds between requests, at most 300 a day, runs between 18:00 and
  06:00 and a contact email in the User-Agent (docs/research/planit-api.md).
- S106 reader: Manchester's democracy site answered HTTP 403 for the October 2023
  schedule. The same file also failed through this session's web fetch tool earlier the
  same day, so the refusal is not only aimed at GitHub's network; the cause is unknown.

Fixed:
- PlanIt finder: 60 seconds between requests, pages of 500, at most 60 requests a run,
  narrower terrace phrases, and a contact email from the repository variable
  `UKPOPS_CONTACT_EMAIL` (none is written in the code). The summary says when the cap
  stopped a run.
- S106 reader: a 401 or 403 is reported once, never retried or worked round, and the run
  carries on with the next schedule and still writes its review queue and a summary.

Needs the owner:
- Set the repository variable `UKPOPS_CONTACT_EMAIL` to an address PlanIt may use.
- Decide how to get Manchester's schedule (see the thread): a copy downloaded by hand and
  read with `--pdf`, or a relay like OEVM's ADR 0010.

## 2026-12-13: where the lead finders run (decision)

- The owner chose on 13 December 2026 to keep running the lead finders as the GitHub
  Actions workflow "Find leads", accepting that its results (including PlanIt's
  descriptions and addresses, and lines from council schedules) can be downloaded by
  signed-in GitHub users for the 7 days the artifact is kept. Nothing from it is committed
  or published on the site.

Next: the owner runs "Find leads"; then task 5.

## 2026-12-13: section 106 schedule reader (branch claude/s106-schedule-reader)

Stacked on the PlanIt branch until that pull request is merged.

Done:
- `leads/s106_schedule.py`: downloads each schedule listed under `s106_publications` in
  the council files (one request at a time, at least 5 seconds apart, stops on 429 or 503,
  never downloads a cached file twice), or reads a PDF given with `--pdf`. Lists every
  line that mentions public access or public space, with any planning references on the
  same line, in `leads/output/s106-leads.csv`. PDFs stay in `cache/` (gitignored).
- pypdf 7.3.1 added. A second job in the "Find leads" workflow runs the reader.
- 10 tests on an invented PDF built in the tests.

Limits:
- Manchester's schedule could not be opened from this session, so the reader assumes no
  column layout and works line by line. Its first real run will show how well that works.
- Lines from a council document go into the 7-day artifact, as for PlanIt.

Next: run "Find leads" and review the leads; then task 5 (about 10 spaces).

## 2026-12-13: PlanIt lead finder (branch claude/planit-lead-finder)

Stacked on task 4's branch until that pull request is merged.

Done:
- `docs/research/planit-api.md`: the PlanIt API and data dictionary as read on 13 December
  2026 (stored copies), with what is still unknown.
- `leads/planit.py` and `leads/config.yaml`: searches each area (Manchester, Salford) for
  the keywords in blueprint section 5.2, page by page, one request at a time, 5 seconds
  apart, with the project's User-Agent. Stops on HTTP 429 or 503, keeps what it found and
  says to wait at least 10 minutes. Writes `planit-leads.csv` and `planit-summary.txt` to
  `leads/output/` (gitignored).
- `.github/workflows/find-leads.yml`: run by hand only; the review queue is kept as a
  workflow artifact for 7 days. `actions/upload-artifact` v7.0.2 pinned to
  cf430e030ddbb5b0abf93d22962f4752f3646cd9 (git ls-remote, 13 December 2026).
- 14 tests on invented PlanIt responses; nothing contacts PlanIt.

Needs the owner:
- Run "Find leads" once from the Actions tab. Its summary shows the total for each area
  and keyword; a zero total for an area means its name needs changing in
  `leads/config.yaml`.
- The artifact holds PlanIt's descriptions and addresses for 7 days. In a public
  repository, signed-in GitHub users can download artifacts. If that is too public for
  PlanIt's records, the finder can be run on a computer instead.

Next: the Manchester S106 schedule reader.

## 2026-12-13: task 4, council files, and the new order (branch claude/task-4-councils)

Done:
- The owner chose "finders first" on 13 December 2026: the Phase 2 lead finders come after
  task 4 and before task 5. Blueprint section 12 updated.
- `data/councils/manchester.yaml` and `salford.yaml`. Every value was read on 13 December
  2026 and each file lists its sources: planning.data.gov.uk entities 207 (Manchester) and
  301 (Salford) for the codes, and each council's own planning page for the register
  address and its copyright wording.
- Council files now need `sources` (what each source gave, its address and the date read).
  The validator refuses future dates. JSON Schema re-exported.
- DATA_LICENCES.md lists planning.data.gov.uk and the council websites.

Found on the way:
- Both councils' planning registers have moved to a new system (addresses under
  `arcusbe.manchester.gov.uk` and `salfordcitycouncil.my.site.com`).
- Manchester's October 2023 S106 schedule (blueprint section 15) could not be opened from
  this session; whether a newer one exists still needs checking.
- This session's network cannot reach council sites, PlanIt or planning.data.gov.uk from
  the shell. Pages were read through a web fetch tool instead. The lead finders will run in
  GitHub Actions, which can reach them.

Next: the PlanIt lead finder, then the Manchester S106 schedule reader.

## 2026-12-13: owner's decisions D1 to D7 (branch claude/owner-decisions)

Done:
- Recorded the owner's decisions in ADR 0003 and blueprint section 13: D1 ODbL 1.0 for the
  dataset; D2 Apache-2.0 for the code; D3 keep both comparison groups, with a filter that
  hides "Customers only" (task 6); D4 no hand-picked seed list, candidates come from
  Claude and the discovery workflows; D5 keep "UK-POPS" for now; D6 custom domain later;
  D7 at least 5 seconds between requests to council sites.
- ODbL wiring: `data/LICENCE.md`, `DATA_LICENCES.md`, README and the data licences page,
  with a test that they all name ODbL.

Name ideas for D5 (for the owner, nothing changed): "Public Spaces, Private Land",
"Open to All?", "Who Owns This Square?", "Common Ground Map", "POPS Map UK".

Needs the owner:
- With no seed list, the Phase 2 lead finders may need to come before task 5. Confirm the
  order.
- Needs checking: whether to pair ODbL with the Database Contents License, as
  OpenStreetMap does.

Next: task 4, council files for Manchester and Salford.

## 2026-12-13: first deploy

- Task 3 merged (pull request 3). CI passed with all 118 tests, including the browser,
  axe and Lighthouse tests, on GitHub's runners.
- The "Deploy site" workflow (run 49137667067) built and deployed the site. GitHub's
  deployment record gives the address `https://mcrdavid.github.io/UK-POPS/`, as the
  blueprint expected.
- Not yet checked: the live pages and whether GitHub Pages sets a cookie. This session's
  network cannot reach `mcrdavid.github.io`, so the owner or a later session must check
  (one request, look for `Set-Cookie`) and record the result in
  docs/PRIVACY_AND_COOKIES.md.
- CodeQL default setup ran on 13 December 2026 (its "CodeQL Setup" run succeeded).
- Dependabot's version updates have not run since task 1 added the files; the next
  scheduled run is a Monday. The owner can start one from Insights > Dependency graph >
  Dependabot ("Check for updates").

Waiting for the owner: decisions D1 to D7 in blueprint section 13, and the GitHub
settings in docs/GITHUB_SETTINGS.md (rulesets with the new CI checks, Pages environment
limited to `main`, labels).

## 2026-12-13: task 3, site skeleton and deploy (branch claude/task-3-site)

Done:
- Tasks 1 and 2 merged (pull requests 1 and 2), after the owner said on 13 December 2026
  that Claude may merge its own pull requests when checks are green. CLAUDE.md updated.
- `pipeline/build_site.py` renders `site/templates/` with Jinja2 (autoescaping on):
  home page with a map preview and no data, about, privacy, accessibility, disclaimer,
  data licences, security and 404 pages; MapLibre GL JS 6.22.0 with its licence and
  notices; `assets/config.json`; an offline map style (`--offline-style`); `sitemap.xml`,
  `robots.txt` and `.well-known/security.txt`.
- `DISCLAIMER.md`, `DATA_LICENCES.md`, `docs/PRIVACY_AND_COOKIES.md`, ADR 0002.
- Tests: build checks (Content Security Policy, referrer policy, footer links, disclaimer,
  no inline scripts or styles, escaping, links, no storage interfaces in the site's or
  MapLibre's code, security.txt expiry) and browser tests (no cookies, storage, service
  workers or outside requests on any page; map buttons; dark style; works without
  JavaScript; keyboard; axe WCAG 2.2 AA on phone and wide screens; reflow at 320 pixels;
  Lighthouse accessibility at least 0.95 on a phone). 118 tests pass locally.
- `.github/workflows/deploy.yml` and a CI job that runs the browser tests.

Blueprint points found out of date (for the owner):
- Section 8.3 says MapLibre has "three production bundles". In 6.22.0,
  `maplibre-gl-shared.mjs` is an empty file in the published package (checked with
  `npm pack --dry-run` on 13 December 2026), so there are two bundles plus the CSS.
- Section 8.3 and the draft notice in 8.4: OpenFreeMap's privacy page, dated 11 December
  2026, also says IP addresses may be logged for up to 30 days during a security
  incident. The notice on the site says so.

Not yet checked (after the first deploy):
- The site address. Expected `https://mcrdavid.github.io/UK-POPS/` (blueprint 6.5).
- Whether GitHub Pages sets any cookie (one request, look for `Set-Cookie`).
- Some outside web addresses on the pages (GitHub's privacy statement and OpenFreeMap's
  terms) could not be opened from this session's network on 13 December 2026. OpenFreeMap's
  privacy page and GitHub's Pages page were read as stored copies.

Next: merge task 3, check the first deploy, then the owner's decisions (blueprint section
13) before task 4.

## 2026-12-13: task 2, schema and validator (branch claude/task-2-schema-validator)

Stacked on task 1's branch until that pull request is merged.

Done:
- `schema/models.py`: Council, Space, Source, Access, Ownership, Location, Rule and
  Verification, with the publication rules of blueprint sections 3.3 and 3.5.
- `schema/export.py` writes `schema/json/space.schema.json` and `council.schema.json`; CI
  fails if they are out of date.
- `pipeline/validate.py` checks `data/` (or `--data PATH`); CI runs it. `data/` has no real
  files yet, so it reports 0 councils and 0 spaces.
- Fictional fixtures in `tests/fixtures/data/` (Example Council, Example Square from blueprint
  section 3.2, and Example Riverside Walk with its basis not yet confirmed).
- 59 new tests, one or more for every rule. ADR 0001 records how the rules were turned
  into checks, including which source kinds can prove each legal basis.
- Dependabot's first runs on `main` (13 December 2026) all failed with "file not found"
  for each ecosystem, as expected before task 1 adds the files. Logs read the same day.

Needs the owner: ADR 0001's list of source kinds for each legal basis is an
interpretation of blueprint section 3.3; please check it.

Next: task 3, site skeleton and deploy.

## 2026-12-13: task 1, scaffold and CI (branch claude/project-thread-dwj09t)

Done:
- Task 0: the starter pack was pushed as the first commit on `main` (the repository had no
  commits when checked by `git ls-remote` on 13 December 2026).
- LICENSE (Apache-2.0, copied from OEVM), `.gitignore`, `.python-version` (3.12),
  `pyproject.toml` and `uv.lock` (pydantic, pyyaml, jinja2; dev: pytest, ruff, pre-commit,
  jsonschema, playwright), `package.json` and `package-lock.json` (maplibre-gl 6.22.0,
  axe-core 4.14.1 and lighthouse 13.8.0, each pinned exactly).
- `.pre-commit-config.yaml` as in OEVM (detect-secrets v1.5.0 with a fresh, empty
  `.secrets.baseline`, pre-commit-hooks v6.0.0, the em dash and British spelling hooks).
- `.github/workflows/ci.yml`: lint, format, tests, pip-audit 2.10.1 on an export of
  `uv.lock`, `npm audit`, every pre-commit hook on every file and the fake key canary.
- Tests that every action is pinned to a 40-character SHA with its version comment, that
  workflows are read-only by default, never use `pull_request_target` and never keep the
  checkout token.

Action pins, looked up with `git ls-remote` on 13 December 2026 (newest release tag):

| Action | Version | Commit |
|---|---|---|
| actions/checkout | v7.0.1 | 3d3c42e5aac5ba805825da76410c181273ba90b1 |
| actions/setup-node | v7.2.0 | 8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce |
| astral-sh/setup-uv | v10.4.2 | 36300bab3f61b84e19f32b6bd26b7897f3c7e951 |
| actions/cache | v6.1.0 | 55cc8345863c7cc4c66a329aec7e433d2d1c52a9 |
| actions/upload-pages-artifact | v5.0.0 | fc324d3547104276b827a68afc52ff2a11cc49c9 |
| actions/deploy-pages | v5.0.1 | 368f82528645a54fb793d4d04e342629a3f51346 |

Blueprint points found out of date (not worked round; for the owner):
- Section 10 says `astral-sh/setup-uv` is on v7. The newest release on 13 December 2026 is
  v10.4.2, which is what CI uses.
- Section 8.3 checked MapLibre GL JS 6.21.0. The newest release on 13 December 2026 is
  6.22.0 (npm), which is pinned. Its storage check is repeated in task 3 by a test.
- OEVM's own workflows (commit 9c0b50f) refer to actions by tag (for example
  `actions/checkout@v7`), not by commit SHA. UK-POPS pins SHAs as the blueprint asks.

Next: task 2, schema and validator.

## 2026-12-13: starter pack prepared (chat, before the first session)

Done:
- Blueprint, CLAUDE.md, README, SECURITY.md, GitHub settings checklist, this log and the
  Dependabot configuration written in a chat with Claude, from research on 10 and 13
  December 2026 (sources in blueprint section 15).
- The Dependabot file was checked against the Dependabot schema bundled with
  check-jsonschema 0.40.0: valid.
- OEVM read for patterns at commit 9c0b50f (11 December 2026).

State of the repository:
- `MCRDavid/UK-POPS` is public and had no commits when checked on 13 December 2026.
- The owner reports that GitHub's security settings are switched on and that the Pages
  source is set to GitHub Actions. Not yet checked by Claude (docs/GITHUB_SETTINGS.md).

Next:
- Task 0 if the repository is still empty, then blueprint tasks 1 to 3.

Waiting for the owner:
- Decisions D1 to D7 in blueprint section 13.
