# Manchester and Salford planning registers

Checked 13 December 2026 with the register probe (leads/register_probe.py), run from
GitHub Actions, and a web fetch tool for robots.txt.

## Access

- Both registers run on Salesforce Experience Cloud ("Arcus BE" public register), at the
  addresses in data/councils/*.yaml.
- robots.txt on both hosts allows all crawlers, except the password reset page. Each
  lists sitemaps; Manchester's sitemap index lists building control applications, not
  planning applications.
- A headless browser with an honest User-Agent (project name, link and contact address)
  got HTTP 200 on both, with no bot check. Pages are built by JavaScript from
  `/pr/s/sfsites/aura` requests, so a plain HTTP client sees an empty page.
- Manchester's committee papers site (democracy.manchester.gov.uk) is different: it
  refused automated clients (HTTP 403) and showed a bot check in a browser. It is not
  fetched automatically.

## How a search works

- The register page has one quick search box (keyword, reference, postcode or address)
  and an advanced search. Pressing Enter shows results for planning applications,
  appeals, enforcement, tree preservation orders and building control.
- Each result links to a record page: `/pr/s/detail/<record id>` (Manchester) or
  `/pr/s/planning-application/<record id>/<reference>` (Salford).
- A record has Details, Comments and Files tabs; the Files tab is the record address
  with `?tabset-<id>=3`. Files are listed 20 a page with date, description and a
  download link at `/pr/sfc/servlet.shepherd/version/download/<file id>`.
- Manchester 127944/FO/2020 (a test reference from the S106 schedule): 39 files; the
  file dated with the decision notice date had a number for its name, so a decision
  notice cannot always be found by name.
- Salford "public realm" quick search found applications to discharge conditions that
  name public realm conditions on earlier permissions, which is a useful lead type.

## Personal data

Records show names of applicants, agents and officers. The probe removes those values
before anything is printed or saved; the finder must do the same and never store them
(CLAUDE.md: organisations only). An early probe run printed one name to a public run log
on 13 December 2026; the owner approved deleting that log and it was deleted the same
day.

## Copyright

Manchester says submitted plans and documents are protected by copyright and further
copies need the owner's permission; Salford says its published applications are subject
to copyright restrictions (data/councils/*.yaml). The finder may read a document to find
leads, but never commits, uploads or republishes it, and links to the council's copy.

## First runs of the finder (13 December 2026)

- Keyword "public realm" on Manchester listed 25 planning applications. The first one
  opened had 120 files over 6 pages; none was flagged by name.
- Reference 127944/FO/2020: 39 files over 2 pages; the decision notice was flagged by
  its date (it is named only by a number). No S106 agreement was among its files,
  although Manchester's S106 schedule lists a public realm sum for it, so agreements may
  sit under another reference or outside the register (needs checking).
- Newer Manchester references look like PLA-2026-002506, not the older 000000/XX/0000
  form.

## Still to check

- Each council's general website terms for automated use (needs checking).

## Reading the flagged documents (13 December 2026)

leads/documents.py downloads each file the finder flagged from the council's own register,
holds it in memory only, reads its text and lists one-sentence passages about public access
with their page and the nearest condition, clause or schedule number. Passages are leads to
read the document by eye; the clause recorded in a space file comes from that reading. Not
yet tried against the real registers when written: whether the download links work for a
guest without a browser session needs checking on the first run.

Scanned documents (added 13 December 2026, at the owner's question): pages with no text
layer are read with Tesseract OCR (5.3.4 when tested here), via a temporary image that is
deleted at once. Each passage records whether it came from OCR and the mean word
confidence; under 80 per cent it is marked for word-by-word checking, and every OCR
passage is checked against the council's own copy before anything is published.

## Keyword review (13 December 2026)

The owner asked whether the searches were too narrow. The first run found most spaces
through "public realm", and missed ones described in other words. Added:

- PlanIt: "public open space", plaza or piazza, "pocket park", pedestrian, public or
  through route, permissive path or route, "open to the public". Repeat runs ask only for
  changes, so the extra cost after each first search is about one request a night.
- Registers: public open space, plaza, piazza, pedestrian route, open to the public. The
  page cap (150 a night) is unchanged, so the backlog takes longer but nothing is skipped.
- Document reader: plazas, piazzas, pocket parks, pedestrian and through routes, linear
  parks, riverside walks, public parks, paths and footpaths; and a new topic for hours and
  closures (24 hours, at all times, dawn to dusk, opening hours, closed to the public).
  Up to 10 passages a file, strongest first.

Still left out on purpose: "terrace" and "open space" alone (hundreds of houses and
housing schemes) and "amenity space" (in almost every residential scheme).

## How quick search results page (checked 21 December 2026)

- Manchester, "open to the public": "Showing 1 to 25 of 112 results", 25 to a page, with a
  "Next" link that the finder can click ("Showing 26 to 50", then "51 to 75"). Before
  21 December the finder read only the first page of each search, so later results were
  never reached and each night repeated the same applications.
- The finder now reads a few result pages per search and remembers the next page in its
  state, so the next run carries on from there and starts again at page 1 after the last.
  A live test started at page 4 of that search as expected.

## Advanced search by decision date (checked 25 December 2026)

- Both registers' "Advanced search" for planning applications has a description field and
  date ranges. Manchester: "Valid date from/to" and "Decision notice sent from/to".
  Salford: "Valid date from/to" and "Decision date from/to". Read on the register pages
  https://arcusbe.manchester.gov.uk/pr/s/register-view?c__r=Arcus_BE_Public_Register and
  https://salfordcitycouncil.my.site.com/pr/s/register-view?c__r=Arcus_BE_Public_Register.
- A search keeps its form in the address, as base64 JSON in the c__q parameter. On both
  registers the description field is arcusbuiltenv__Proposal__c (PA_ADV_Proposal) and the
  decision date from field is arcusbuiltenv__Decision_Notice_Sent_Date_Manual__c
  (PA_ADV_DecisionNoticeSentDateFrom). An address built with only those two filters and an
  ISO date (2026-12-01) returned results on both registers.
- Typing a date into the Manchester form read 01/12/2026 as 12 January, so the finder
  builds the address itself rather than filling in the form.
- The description field matches words in the proposal: "landscape" found nothing on
  Manchester where "landscaping" found 23 decisions since 1 November 2026.
- Why it matters: on 24 December the quick searches were nearly used up (728 applications
  skipped as already read, about 500 of 1,200 pages unused). A dated search each night
  lists only recent decisions, so new decision notices are read first.

## The 250 result cap and older applications (checked 25 December 2026)

- Both registers' quick search lists at most 250 results, newest first. Manchester
  "management plan" and "public realm" each showed "Showing 1 to 25 of 250 results"; the
  first page of "management plan" ran from 21 December back to 4 November 2026. Salford
  "management plan" also showed 250. So applications older than the newest 250 for a word
  were never reached by the quick search, however many pages a run had.
- The advanced search takes "Valid date from" and "Valid date to" (field
  arcusbuiltenv__Valid_Date__c, PA_ADV_DateValidFrom and PA_ADV_DateValidTo). Manchester,
  description "management plan", valid 1 January to 31 December 2024: "Showing 1 to 25 of
  91 results". Description "public realm", valid 2010 to 2012: 20 results, back to March
  2010. Salford, "public realm", valid 2015 to 2016: 24 results.
- The description search matches the words of the proposal only, so it finds fewer
  applications than the quick search for the same words.
- The finder now walks back one year at a time for each keyword (halving a window that
  fills the 250), to 1 October 2005, after its other searches. A live test on Manchester
  with "management plan" listed 106 applications for the year to 25 December 2026 and read
  them in order until its test page limit.

## What the results say about decisions, and long date windows (checked 29 December 2026)

- Read on both registers' search pages (addresses above) with a few searches.
- Each result links to its record with the reference as the link's text, so a reference
  read before can be recognised without opening the record.
- Salford's results give a decision date. Manchester's give the valid date and a status but
  no decision date; the status is "Final" once decided (1,649 of the 1,650 Manchester
  records with that status read from 21 to 27 December had a decision date). So the finder
  treats either as a sign that an application has been decided.
- The footer of the page follows the last result with no gap in its text, so single line
  values are cut at one line.
- A long window of valid dates silently lists too few results. Manchester, description
  "community space", 1 October 2005 to 28 December 2026: 1 result, where the same years
  searched one at a time listed 8. January 2009 to December 2013: 2, against 4. One year
  windows look complete: "public realm" in 2024 listed 21, and its two halves 11 and 10.
  So the walk back through older applications keeps to one year at a time.
