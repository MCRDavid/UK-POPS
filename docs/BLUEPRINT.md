# UK-POPS: Project Blueprint

Version 1, 13 December 2026. Written with an AI assistant from research done on 10 and 13
December 2026. Everything here about law, licences and policy is general information, not
legal advice. Where a fact could not be checked it says so.

## TL;DR

- **What:** a free, open map and directory of privately owned public spaces (POPS) in the UK:
  squares, parks, routes, terraces and sky gardens that look public but sit on private or
  part-private land. For each space it records who owns and runs it, what legal basis (if
  any) keeps it open, the stated rules and hours, and links to the documents that say so.
- **Where first:** Manchester and Salford. The data model and site are built for the whole
  UK, one council at a time.
- **How:** one YAML file per space, reviewed through pull requests; a Python build that
  validates the data and writes a static site; GitHub Pages deployed by GitHub Actions.
  Same front-end pattern as OEVM: MapLibre GL JS served from the site, OpenFreeMap basemap.
- **Privacy:** no cookies and nothing stored on visitors' devices. No analytics, no accounts,
  no third-party scripts or fonts. OpenFreeMap is the only outside host.
- **Accessibility:** WCAG 2.2 AA. Every space has its own plain HTML page and the list works
  without JavaScript; the map is an extra, never the only way in.
- **Accuracy first:** a legal access basis is shown only when a primary document has been
  read and its clause recorded. Until then the site says "Not yet confirmed".

## Key decisions

| Decision | Choice | Why |
|---|---|---|
| Data store | One YAML file per space in `data/spaces/<council>/`, plus `data/councils/` | Easy to review in pull requests; history in git; no database to run |
| Build | Python 3.12, uv, Pydantic v2, Jinja2 with autoescaping | Same tools as OEVM; autoescaping keeps document text from becoming markup |
| Hosting | GitHub Pages, source "GitHub Actions" | Free; owner has already switched the source to Actions |
| Map | MapLibre GL JS from npm, copied into the build | No script host is contacted; same as OEVM ADR 0008 |
| Basemap | OpenFreeMap (Liberty, and Dark for dark mode) | No key, no cookies by its own statement; the owner chose it for OEVM |
| Storage on devices | None at all in version 1 | No cookie banner needed and nothing to explain beyond hosting |
| Accessibility | WCAG 2.2 AA; list and space pages are the primary way in | Map canvases cannot be reached by screen readers |
| Evidence | Every fact has a source; legal claims need a primary document and clause | The project's value is being right |
| Council documents | Link to the council's own page; never rehost PDFs or plans | Copyright; see section 9 |
| Discovery tools (PlanIt) | Used to find leads only; never published or cited as evidence | PlanIt states no licence for its records |
| Supply chain | Actions pinned to commit SHAs; Dependabot with a 7-day cooldown | Owner has switched on GitHub's security settings |

## 1. Goal and scope

### What counts as a POPS here

A space the public can walk into for free, without buying anything, that is not simply a
council-owned street or park. Typical examples: a square in a commercial estate, a riverside
walkway kept open under a planning agreement, a podium garden, a public route through a
development, or a free viewing gallery at the top of a tower.

The map also shows two comparison groups, clearly labelled, because they answer the
questions people ask about POPS:

- **Customers only:** high-level bars, restaurants and paid attractions, which show the
  contrast with London's free viewing galleries (section 2).
- **Public land run by someone else:** for example a charity running a park on land owned
  by a public body. Not a POPS, but often mistaken for one.

Whether to keep these comparison groups is decision D3 in section 13.

Decision D9 (13 December 2026, ADR 0007) widens this: open spaces on public land are listed
too, with their own pin, and every space shows its owner or "Not yet confirmed". The focus
stays on spaces whose status people may not know, not ordinary streets and long-standing
parks.

### Users

Residents, visitors, researchers, students, journalists, councillors and planning officers.
The site assumes no knowledge of planning law: every term is explained in plain English.

### Not in scope

- Legal advice, or any judgement that an owner is or is not complying with an agreement.
- Live information (opening today, events). Hours are as stated in a dated source.
- Accounts, comments, uploads or any other content from visitors on the site itself.
  Corrections come through GitHub issue forms (section 6.6).

### Geography

The design is UK-wide: councils are added one at a time through `data/councils/`. Phase 1
covers Manchester City Council and Salford City Council. New Bailey and MediaCityUK are in
Salford, so a Manchester-only search would miss them.

England and Wales use section 106 agreements. Scotland and Northern Ireland have their own
planning agreements under different Acts; check the right legislation before adding a
council there (not researched yet).

## 2. Why this is worth doing (context, checked 10 to 13 December 2026)

- **London has a policy for free high-level access; Manchester's draft plan does not.** The
  London Plan 2021, Policy D9 part D, expects free-to-enter publicly accessible areas in
  tall buildings where appropriate, normally at the top of the more prominent ones. Horizon
  22 in the City of London is free because its planning permission required it; visitors
  book a free slot and a few walk-in places are released each day. Manchester's Local Plan
  (Publication Draft, Regulation 19, 2026) Policy D3 Tall Buildings, pages 193 to 195, does
  not require or encourage free public access, viewing galleries or public roof terraces.
  Its developer contributions policy (DC1) lists public realm improvements as something the
  council may seek. The draft says submission for examination is likely in December 2026.
- **Little is published centrally.** Manchester has supplied no records to the government's
  developer agreement dataset on planning.data.gov.uk (checked 10 December 2026). In 2017
  the Guardian mapped about 50 pseudo-public spaces in London; when it asked other cities,
  Manchester was among those that declined to say how many they had.
- **Researchers and practitioners are already looking at it.** Manchester Metropolitan
  University's Institute of Place Management published an open access paper in 2025
  (Kanellopoulou, Ntounis and Millington, Journal of Urban Management, CC BY 4.0) studying
  how Great Northern, First Street and Mayfield Park are managed. CityCo runs a POPS Forum
  for city-centre POPS managers (its page is password protected). Confidentials published a
  series on Manchester's POPS in late 2018.
- **Ownership is often more mixed than "private".** Mayfield is owned by the Mayfield
  Partnership (LCR, Manchester City Council, Transport for Greater Manchester and Landsec).
  Castlefield Viaduct is owned by the Department for Transport, maintained by National
  Highways and run as a park by the National Trust. The MMU paper (section 4.3) says Great
  Northern's public realm is held on a long-term lease from the council. The data model must
  handle all of these, not just "private".

Sources are listed in section 15.

## 3. Data model

### 3.1 Files

```
data/
  councils/<council-id>.yaml        one file per council (section 3.4)
  spaces/<council-id>/<slug>.yaml   one file per space
```

A space's id is `<council-id>/<slug>`, for example `example/example-square`, and its page
is `/spaces/<council-id>/<slug>/`. Slugs are lower case, words joined by hyphens, and never
change once published (add a redirect page if a space must be renamed).

### 3.2 A space file (fictional example)

The place, company names and reference below are invented. Tests use fictional fixtures
like this; real files hold only sourced facts.

```yaml
id: example/example-square
name: Example Square
other_names: []
council: example
status: open                 # open | partly_open | under_construction | approved | proposed | closed | unknown
space_type: square           # square | park | route | courtyard | terrace | roof_garden | viewing_gallery | atrium | other
level: ground                # ground | podium | elevated | rooftop | indoor | unknown
location:
  point: [-2.2400, 53.4800]  # longitude, latitude (WGS84)
  how_placed: Placed by hand at the centre of the space shown on the council's site plan
ownership:
  type: private              # private | public_private_partnership | public_body | charity | university | unknown
  owner: Example Estates Ltd # organisations only, never a private individual
  manager: Example Estate Management Ltd
  sources: [s1]
access:
  basis: planning_obligation # see section 3.3
  free_to_enter: "yes"       # "yes" | "no" | unknown
  booking: none              # none | required | recommended | unknown
  hours: "07:00 to 23:00 every day"
  closures: May close for events and maintenance
  step_free: unknown         # "yes" | partly | "no" | unknown
  rules:                     # rules stated by a source, each with its source
    - text: No cycling
      source: s2
  sources: [s1]
sources:
  s1:
    kind: s106_agreement
    title: Section 106 agreement for application EX/0000/2020
    publisher: Example Council
    url: https://example.invalid/planning/EX-0000-2020   # the publisher's own page
    planning_reference: EX/0000/2020
    clause: Schedule 4, paragraph 2
    document_date: 2020-06-01
    checked: 2026-12-13
  s2:
    kind: site_visit
    title: Sign at the north entrance
    checked: 2026-12          # month only for site visits (section 9.5)
verification:
  level: document_checked    # unverified | document_checked | site_checked
  last_reviewed: 2026-12-13
summary: >-
  Two to four plain English sentences in our own words. No quotation longer than one
  sentence, and only where the exact words matter.
```

Source `kind` values: `s106_agreement`, `unilateral_undertaking`, `decision_notice`,
`committee_report`, `management_plan`, `regeneration_framework`, `council_report`,
`listing`, `research`, `news`, `site_visit`, `openstreetmap`, `other`.

### 3.3 Access basis (how the space is kept open)

| Value | Label on the site | Evidence needed before it is shown |
|---|---|---|
| `public_highway` | Public highway | The council's record that it maintains the route as a highway, or a dedication agreement |
| `planning_obligation` | Public access secured by a planning agreement | The section 106 agreement or unilateral undertaking, with clause |
| `planning_condition` | Public access required by a planning condition | The decision notice, with condition number |
| `lease_or_licence` | Public access set by a lease or licence | A published council report or other public source naming the arrangement |
| `public_land` | Owned by a public body | A published source naming the owner |
| `permissive` | Open by the owner's choice | The space is open and checks of its planning history found no legal duty |
| `customers_only` | Customers only | The venue's own published terms or listing |
| `unknown` | Not yet confirmed | Nothing; this is the default |

Rules:

- `public_highway`, `planning_obligation`, `planning_condition` and `lease_or_licence` need a
  source with `kind`, `url`, `clause` (or condition number) and `checked`, and
  `verification.level` of `document_checked` or `site_checked`. The validator enforces this.
  Until then the site shows "Not yet confirmed".
- An approved or proposed space keeps the basis its documents give it, with its `status`
  showing it is not open yet.
- Never infer a basis from what a space looks like, from news coverage or from a lead.

The Highways Act 1980 requires highway authorities to keep a list of streets maintainable
at public expense (section 36, not re-checked for this blueprint). That list is the likely
evidence for `public_highway`.

### 3.4 A council file

```yaml
id: manchester
name: Manchester City Council
nation: england
ons_code: E08000003
local_planning_authority_code: E60000027
planning_data_organisation: local-authority:MAN
planning_register_url: <the council's own search page, checked on the day it is added>
document_terms: <what the council's copyright notice says, with its URL and the date read>
s106_publications: <links to published S106 schedules or reports, if any>
notes: <anything that affects how its documents can be found or used>
```

The three codes above were checked on planning.data.gov.uk's entry for Manchester City
Council (entity 207) on 13 December 2026: `E08000003` is the local authority district,
`E60000027` the local planning authority and `local-authority:MAN` the organisation. Look up
every other code and address on the day it is added; never fill one in from memory.

### 3.5 Publication rules (enforced by the validator)

1. Every space has at least one source with a URL or a dated site visit.
2. Every claim about ownership, access basis, hours or rules points at a source id.
3. Legal access bases need the evidence in section 3.3.
4. Organisations only: no names of private individuals anywhere (owners, signatories,
   staff, neighbours).
5. Text fields are plain text. The build escapes them; no HTML or Markdown is rendered.
6. `last_reviewed` is shown on every space page. A space not reviewed for 18 months shows a
   "may be out of date" note.

## 4. Sources and how each is used

| Source | Used for | Terms (checked) | Rules |
|---|---|---|---|
| Council planning registers (Manchester Public Access; Salford Public Register) | Primary evidence: agreements, decision notices, reports | Manchester's notice says submitted material is protected by copyright and further copies need the copyright owner's permission (read 10 December 2026) | Link to the council's page; record clause references; never commit or republish the documents |
| Manchester's annual S106 monitoring report to scrutiny, Appendix 2 "Schedule of Agreements" | List of application references with S106 obligations, by ward | Council report, published on its democracy site | Use to find references to check; latest version found is dated October 2023 |
| planning.data.gov.uk | Context layers (conservation areas, listed buildings) and developer agreements where councils supply them | Open Government Licence v3.0 | Attribution on the data licences page; Manchester supplies no developer agreements yet |
| Council regeneration frameworks (SRFs) and local plans | Proposed and approved spaces; policy context | Council documents | Link, summarise in our own words |
| PlanIt (planit.org.uk) | Finding candidate applications by keyword, area and date | No licence stated for its records; its API is rate limited | Discovery only; never republished, never cited as evidence; credited as a tool on the About page |
| OpenStreetMap | Optional footprints of spaces, later | ODbL 1.0 | A separate layer with "© OpenStreetMap contributors"; affects the data licence choice (D1) |
| Research and journalism (for example the MMU paper, CC BY 4.0) | Leads and context | Varies | Cite; facts in our own words; check against primary sources before relying on them |
| Site visits by the maintainer | Stated rules, signs, hours, step-free access | Our own observations | Month only, no times, no photos of people (section 9.5) |

### Starting leads (unverified)

Names that came up in the research so far. Each needs primary sources before it appears on
the map. There is no hand-picked seed list: Claude and the discovery workflows find
candidates (decision D4).

- Manchester: Hardman Square (Spinningfields); First Street and Tony Wilson Place; Great
  Northern; Mayfield Park; Circle Square; NOMA; public realm around Great Jackson Street and
  Deansgate Square; the lift, stairs and landscaping proposed at Deansgate-Castlefield tram
  stop as part of Viadux (check whether they were built).
- Salford: New Bailey; MediaCityUK.
- Public land run by others: Castlefield Viaduct (National Trust).
- Customers only (if D3 keeps the group): high-level bars and restaurants in the city
  centre; the approved Lighthouse tower at Great Jackson Street (plot D), whose plans put a
  public restaurant on the top floor. Viadux 2's 18 metre podium terrace is a residents'
  amenity according to its architects, so it is not a public space.

## 5. Pipeline

### 5.1 Phase 1: by hand, validated

- Spaces are researched and written by hand (with Claude's help) in pull requests.
- `uv run python -m pipeline.validate` checks every file against the schema and the
  publication rules.
- `uv run python -m pipeline.build_site --out build` writes the site, the downloads
  (`data/spaces.geojson`, `data/spaces.csv`) and `sitemap.xml`. The committed `site/`
  folder (templates, CSS, JavaScript) is never written to.

### 5.2 Phase 2: discovery helpers (leads, not data)

- `leads/planit.py`: searches PlanIt by bounding box, keywords (public realm, public
  square, public access, walkway, terrace, roof garden, viewing gallery, management plan)
  and dates. Small pages, one request at a time, backing off on HTTP 429.
- `leads/manchester_s106.py`: reads the published Schedule of Agreements PDFs and lists
  references whose obligations mention public realm or access.
- Output goes to a review queue that is not committed (a gitignored folder, or a workflow
  artifact). Leads worth checking become GitHub issues that link to the council's own page.

### 5.3 Phase 3: document checks

- Fetch only the documents named in a lead, politely (section 5.4), into a local cache that
  is never committed.
- Extract text (pdfplumber or pypdf; OCR with Tesseract for scans).
- Claude reads the text in the session and proposes field values with clause references in
  a pull request. The owner checks the clause against the council's own copy before merging.
- Making a temporary copy for this kind of computational analysis for non-commercial
  research is covered by section 29A of the Copyright, Designs and Patents Act 1988, as far
  as can be told without legal advice; publishing the copy is not.

### 5.4 Polite access rules

- User-Agent: `UK-POPS/<version> (+https://github.com/MCRDavid/UK-POPS)`.
- One request at a time to each host, at least 5 seconds apart for council sites (the owner
  may change this). Respect robots.txt and each site's terms. Stop on HTTP 429 or 503 and
  wait for the time asked, or at least 10 minutes.
- Cache responses and never fetch an unchanged document twice.
- Never sign in, solve a CAPTCHA, rotate addresses or hide who is asking.
- Run by hand or at most weekly. Tests use recorded fixtures and never contact live sites.

## 6. The website

### 6.1 Pages

| Page | Content |
|---|---|
| `/` | Short introduction, search, filters, the map and the full list of spaces grouped by council |
| `/spaces/<council>/<slug>/` | Everything known about one space, with sources, dates and a "report a correction" link |
| `/councils/<council>/` | Coverage, where its documents live, its policy context |
| `/about/` | What POPS are, the method, what each access basis means, glossary |
| `/data/` | Downloads (GeoJSON and CSV) and the data licence |
| `/data-licences/` | Every source, its licence and attribution |
| `/privacy/` | Privacy and cookies notice (section 8.4) |
| `/accessibility/` | Accessibility statement (section 7.4) |
| `/disclaimer/`, `/corrections/`, `/security/` | As in OEVM |

The list and every space page are complete HTML from the build. JavaScript adds search,
filters and the map; without it the site still works.

### 6.2 Map

- MapLibre GL JS, pinned in `package.json`, copied into the build with its licence and the
  notices of what it bundles. No CDN.
- OpenFreeMap Liberty style; its Dark style when the device prefers dark. Attribution
  control always expanded; the footer repeats the credit.
- Content Security Policy in a meta tag, as GitHub Pages cannot send headers: scripts,
  styles and fonts from the site only; connections and images also from
  `https://tiles.openfreemap.org`. No inline scripts or styles. `transformRequest` allows
  only this site and OpenFreeMap.
- Referrer policy `strict-origin`, so the tile host never sees filters.
- Spaces drawn as points with a different shape and colour for each access basis group,
  plus a dashed outline for spaces not yet open. The legend repeats every symbol with a
  text label, so colour is never the only cue.
- Zoom buttons and pan buttons (up, down, left, right), so the map works without dragging
  (WCAG 2.2, 2.5.7).
- "Near me" uses the person's position only when they press it, and only in the page (ADR
  0015, 24 December 2026; the plan first left geolocation out of version 1).
- MapLibre popups are not used; details open in a panel built with `textContent`, or the
  space's own page.

### 6.3 Filters and search

Council, access basis, level (ground or above street level), status, free to enter, and a
text search over names. Filter state lives in the page address (`?basis=...&level=...`)
written with `history.replaceState`; the map position goes after `#`. Nothing is stored.

### 6.4 Look and feel

- System font stack, no web fonts. Icons as inline SVG from the site.
- Light and dark themes follow the device's own setting (a CSS media query); a toggle may
  switch for the visit only.
- Respect the device's reduced motion setting (jump, never fly), Windows high contrast
  (forced colours mode) and 400% zoom.

### 6.5 Search engines and sharing

Canonical address, description and Open Graph tags on each page, `sitemap.xml`, and a
schema.org `Dataset` on the data page. The expected site address is
`https://mcrdavid.github.io/UK-POPS/`; confirm it after the first deploy.

### 6.6 Corrections and suggestions

GitHub issue forms only: "Correction", "Suggest a space" and "Privacy question", each
warning that issues are public and asking for no personal information. A contact link
sends security problems and accidentally published personal data to private vulnerability
reporting. Blank issues off. Owners and managers of a space can ask for a correction the
same way; the corrections page explains how requests are handled and how long they take
(best effort).

## 7. Accessibility

### 7.1 Target and law

- Target: WCAG 2.2 level AA on every page.
- The Public Sector Bodies Accessibility Regulations 2018 apply to public sector bodies, so
  not directly to this project. The Equality Act 2010, section 29, covers anyone providing a
  service to the public "for payment or not", which is a good reason to meet WCAG 2.2 AA
  anyway (general information, not legal advice).

### 7.2 Design rules

- The list and the space pages are the accessible primary view. A skip link leads from the
  top of the page to the list. The map is labelled as a visual extra.
- Landmarks (`header`, `nav`, `main`, `footer`), one `h1` per page, headings in order,
  `lang="en-GB"`.
- Every control is a real `button`, `a`, `input` or `select` with a visible label.
- Visible focus on everything; focus never hidden behind sticky bars (2.4.11).
- Text contrast at least 4.5:1; map symbols and focus outlines at least 3:1 against what
  surrounds them.
- Targets at least 24 by 24 CSS pixels (2.5.8); aim for 44 by 44 on touch screens.
- Panels: focus moves into them when they open, the rest of the page is made `inert`,
  Escape closes them, and focus returns to what opened them (as in OEVM).
- Results counts and filter changes announced through a polite live region.
- Reflow at 320 CSS pixels wide with no sideways scrolling on text pages.
- Plain English throughout; legal terms explained where they first appear and in the
  glossary. Council PDFs are often hard to read with assistive technology, so each space
  page summarises what the documents say in our own words.

### 7.3 Testing

- Automated, in CI, against the offline build: axe-core rules for WCAG 2.2 A and AA on the
  home page, the map view, a space page, a council page and the privacy page, failing on
  any violation; Lighthouse accessibility score of at least 0.95 on a phone-sized window;
  a keyboard walk-through test (skip link first, every control reachable, panels close on
  Escape and return focus).
- By hand before launch and after big changes: keyboard only; NVDA with Firefox or
  Chrome; VoiceOver on an iPhone; 400% zoom; Windows high contrast. Record the results in
  `docs/ACCESSIBILITY_TESTS.md`.

### 7.4 Accessibility statement

Publish `/accessibility/`: the target, the date last tested and how, known problems (for
example, map points cannot be reached by screen reader, so use the list), and how to report
a problem.

## 8. Privacy, cookies and storage

### 8.1 The law in short (checked 13 December 2026)

- Regulation 6 of the Privacy and Electronic Communications Regulations 2003 (PECR), as
  replaced by the Data (Use and Access) Act 2025, with Schedule A1 in force from 5 February
  2026, covers cookies and any other storage on a visitor's device, including local
  storage. Schedule A1 allows consent, storage strictly necessary for a service the visitor
  asked for, statistics and appearance preferences (both with clear information and a free
  way to object), and a few other cases.
- The ICO published its final guidance on storage and access technologies on 29 April 2026.
  Read it before adding any storage.
- UK GDPR still applies to personal data such as IP addresses seen by hosts.

### 8.2 Rules for the site

1. No cookies, `localStorage`, `sessionStorage`, IndexedDB, Cache Storage or service
   workers. Nothing is stored, so no consent banner is needed.
2. No analytics, advertising, tracking pixels, social media embeds, fingerprinting, web
   fonts or scripts from other hosts.
3. OpenFreeMap is the only outside host. Any new outside host needs the owner's decision,
   a check of its cookies and storage, and an update to the notice first.
4. Settings live in the page address only.
5. Every page links to the privacy notice.

### 8.3 What has been checked

- MapLibre GL JS 6.21.0 (13 December 2026): its three production bundles contain no
  reference to the Cache API, `localStorage`, `sessionStorage`, IndexedDB,
  `document.cookie` or service workers. Repeat after each major update (a test does this).
- OpenFreeMap's privacy page (read 12 December 2026, stored copy): it says it uses no
  cookies or tracking technologies and keeps no IP addresses in its access logs; error logs
  that may hold IP addresses are deleted after 7 days. Its terms forbid automated
  collection except limited offline downloads, so tests use a local style and never contact
  it. OEVM's header checks in October 2026 found Cloudflare Network Error Logging headers on
  OpenFreeMap's responses; the notice must mention them (as OEVM's does).
- GitHub Pages: GitHub's documentation says visitors' IP addresses are logged and stored
  for security purposes. Whether GitHub Pages sets any cookie must be checked on the
  deployed site (one request, look for `Set-Cookie`) and recorded.

### 8.4 Notice (draft for `/privacy/`)

> **Privacy and cookies**
>
> This site has no accounts, no analytics and no advertising. It sets no cookies and stores
> nothing on your device.
>
> **Who else sees your visit.** The site is hosted by GitHub Pages. GitHub logs visitors' IP
> addresses for security purposes. The background map comes from OpenFreeMap
> (tiles.openfreemap.org), delivered through Cloudflare. To draw the map, your browser asks
> OpenFreeMap for map files for the area on your screen, so it receives your IP address and
> can tell roughly which area you are looking at. OpenFreeMap says it does not use cookies
> and does not keep IP addresses in its access logs. Cloudflare may ask some browsers to
> report failed connections to it (Network Error Logging); this site does not set or control
> that. Your browser may also keep copies of files in its normal cache, as it does for any
> website.
>
> **Links you share.** Your filters appear in the page address, and the map's position
> after the # sign, so you can bookmark or share them. Anyone you send the link to can see
> them. The page tells browsers to send only the site's address, not the full page address,
> with the map requests it makes.
>
> **Contact.** Use the "Privacy question" form on GitHub. Issues are public, so please do not
> include personal information. If your question involves personal data that should not be
> public, report it privately with "Report a vulnerability" on the repository's Security
> and quality tab (called Security on older pages). Both need a GitHub account.
>
> Last updated: (date of publishing).

Check every sentence against the deployed site before publishing, and link the privacy
pages of GitHub and OpenFreeMap.

### 8.5 Tests that enforce this

Browser tests (Playwright with Chromium, offline style, every outside host blocked) load each
page template and fail if: any cookie exists; `localStorage`, `sessionStorage`, IndexedDB or
Cache Storage holds anything; a service worker is registered; or any request goes to a host
other than the test server. A static check fails if the site's own JavaScript or the
copied MapLibre files mention those storage interfaces.

## 9. Legal and content rules (general information, not legal advice)

### 9.1 Copyright and database right

- Facts are not protected by copyright, but documents, plans and drawings are. Write in
  our own words, quote at most a sentence and only where the exact words matter, and always
  name the document and clause.
- Never commit, upload or republish council documents, plans or drawings. Link to the
  council's own page.
- Never copy a whole database (PlanIt, a council register) or a substantial part of one.

### 9.2 Licences

- Code: Apache-2.0, as in OEVM (decision D2).
- Our compiled dataset is under ODbL 1.0 (decision D1, 13 December 2026), which leaves room
  to merge in OpenStreetMap footprints later.
- Each outside source keeps its own licence and gets a row in `DATA_LICENCES.md`.

### 9.3 Fairness and defamation

- Neutral, dated, evidenced wording. Say what a document says and, separately, what was
  observed and when.
- Never state or imply that an owner, manager or council is breaking an agreement or the
  law.
- Use "privately owned public space". Do not label a particular place "pseudo-public"; the
  term may appear only when describing research about it, with its source.
- Corrections and replies from owners are handled promptly, and changes are recorded in the
  space's history (git).

### 9.4 Personal data

- Organisations only. Never the names of private individuals, signatories, staff or
  neighbours, even where a published document includes them.
- No user content on the site, so no moderation duty arises from it.

### 9.5 Site visits and photos

- Record site visits by month only, never the time or the visitor's name: the owner's
  movements are personal data too.
- Version 1 has no photos. If photos are added later: own photos only, no identifiable
  people or number plates, location data removed from the file.

### 9.6 Endorsement

Never use an estate's or council's logo, or suggest any owner, council or public body
endorses the project.

### 9.7 Disclaimer (short version for the README and every page footer)

> UK-POPS is a personal, experimental project for learning about AI tools. Much of its code
> and text is written with an AI assistant, and it will contain mistakes. It says what
> published documents say about public access to privately owned spaces; it is not legal
> advice. Everything is provided "as is", with no warranty. Always follow the signs and
> rules on site.

## 10. Security and supply chain

- GitHub settings: see `docs/GITHUB_SETTINGS.md` (private vulnerability reporting,
  Dependabot alerts and security updates, Secret Protection with push protection, CodeQL
  default setup, read-only workflow permissions, a ruleset protecting `main`, the
  `github-pages` environment limited to `main`).
- Dependabot: `.github/dependabot.yml`; weekly on Monday morning (London time), grouped,
  with a 7-day cooldown for version updates. Security updates are not delayed.
- Actions: every `uses:` is pinned to a full 40-character commit SHA from the action's own
  repository, with the version in a comment on the same line. Look each one up with
  `git ls-remote --tags https://github.com/<owner>/<action>` (or the GitHub API) on the day;
  never type a SHA from memory. The current majors used by OEVM (13 December 2026) are
  `actions/checkout` v7, `actions/setup-node` v7, `astral-sh/setup-uv` v7, `actions/cache`
  v6, `actions/upload-pages-artifact` v5 and `actions/deploy-pages` v5; use the newest
  release at the time.
- Workflows: `permissions: contents: read` at the top; the deploy job alone gets
  `pages: write` and `id-token: write`. `persist-credentials: false` on checkout. No
  `pull_request_target`. Concurrency group for deploys. Retry `deploy-pages` as OEVM does.
- The only secret is `UKPOPS_CONTACT_EMAIL` (owner's choice, 13 December 2026), the contact
  address PlanIt asks for. Any secret goes in Actions secrets and
  is referred to by name only.
- Pre-commit: detect-secrets with a baseline, the standard file checks, and the two local
  hooks from OEVM (no em dashes; British spelling in Markdown and YAML). CI runs them on every
  file and proves the secret scanner blocks a fake key.
- CI audits locked packages: pip-audit on an export of `uv.lock` (GitHub's dependency graph
  may not read `uv.lock`), and `npm audit`.
- Optional, after every workflow is pinned: turn on "Require actions to be pinned to a
  full-length commit SHA" (Settings, Actions, General). It also blocks tag references inside
  composite actions, so check CodeQL and Dependabot still run afterwards.
- `site/.well-known/security.txt` with an `Expires` date under a year away and a test that
  fails 30 days before it. It only counts as a security contact at the top of a domain, so
  it matters only if a custom domain is added (decision D6).

## 11. Repository layout

```
.github/
  dependabot.yml
  ISSUE_TEMPLATE/         correction, suggest-a-space, privacy, config
  workflows/              ci.yml, deploy.yml
data/
  councils/               one YAML file per council
  spaces/<council>/       one YAML file per space
docs/
  BLUEPRINT.md            this file
  PROGRESS.md             session log
  GITHUB_SETTINGS.md      settings to switch on by hand
  PRIVACY_AND_COOKIES.md  rules and the notice text
  ACCESSIBILITY_TESTS.md  manual test record
  adr/                    one file per decision
leads/                    discovery helpers (Phase 2); their output is never committed
pipeline/                 validate.py, build_site.py, publish.py
schema/                   models.py, export.py, json/
site/                     templates, CSS and JavaScript (never written by the build)
  .well-known/security.txt
tests/                    unit, build and browser tests; fixtures/ are fictional
CLAUDE.md, README.md, SECURITY.md, DISCLAIMER.md, DATA_LICENCES.md, LICENSE
pyproject.toml, uv.lock, .python-version, package.json, package-lock.json
.pre-commit-config.yaml, .secrets.baseline, .gitignore
```

## 12. Roadmap

### Phase 0: setup (first session)

0. **First commit (only if the repository is still empty).** The starter pack becomes the
   first commit on `main`. Every later change goes through a branch and pull request.
1. **Scaffold and CI.** LICENSE (Apache-2.0, subject to D2), `.gitignore`, uv with
   `pyproject.toml` (Python 3.12; pydantic, pyyaml, jinja2; dev: pytest, ruff, pre-commit,
   jsonschema, playwright), `package.json` with `maplibre-gl` pinned to an exact version and
   `axe-core` and `lighthouse` as dev dependencies, pre-commit as in section 10, `ci.yml`
   with lint, tests, audits and the secret scanner canary, actions pinned to SHAs.
   Accept: CI green on the pull request; Dependabot shows no configuration errors.
2. **Schema and validator.** Pydantic models for Council, Space, Source, Access, Ownership
   and Verification; JSON Schema export with a CI check that it is up to date;
   `pipeline.validate`; fictional fixtures; tests for every rule in sections 3.3 and 3.5.
   Accept: tests pass; CI validates `data/`.
3. **Site skeleton and deploy.** Jinja2 templates with autoescaping; home page saying the
   map is coming, with the privacy, accessibility, disclaimer, about and data licences
   pages; MapLibre copied into the build; an offline map style for tests; `deploy.yml`;
   the browser, storage, axe and Lighthouse tests of sections 7.3 and 8.5. No real space
   data yet. Accept: site live, all checks green, no cookies or storage, no outside hosts
   in tests.

### Phase 1: first real data

The owner chose on 13 December 2026 to build the Phase 2 lead finders before adding real
spaces, because there is no hand-picked seed list (decision D4). The order is now 4, the
Phase 2 finders, then 5 onwards.

4. Council files for Manchester and Salford, every value checked on the day.
5. Using the leads from Phase 2, research and add about 10 spaces with primary sources,
   honest verification levels and "Not yet confirmed" where needed.
6. Map, legend, filters (including one that hides "Customers only", D3), search, pan and
   zoom buttons, space pages, council pages, downloads (ODbL 1.0, D1).
7. Issue forms and labels; corrections page.
8. About page with method and glossary; context page comparing London Plan D9 with
   Manchester's draft Policy D3, in neutral words.
9. Manual accessibility testing; publish the accessibility statement.

### Phase 2: discovery helpers (built after task 4, before task 5)

PlanIt lead finder; Manchester S106 schedule reader; regeneration framework index; issues
for leads.

### Phase 3: document checks

Polite fetching, text extraction, Claude-assisted reading, owner verification.

### Phase 4: more of the UK

More councils; Freedom of Information or Environmental Information Regulations requests
(for example, lists of agreements that secure public access, and estate management plans);
a record of changes when spaces close or rules change.

### Phase 5: S106 money and obligations (later)

The owner decided on 13 December 2026 that this belongs in UK-POPS (docs/adr/0004).
Show, for every section 106 agreement a council publishes (not only public spaces), what
was required, what the council reports as received and spent, and the status the council
gives. Reuse the S106 schedule reader. Possible sources, all needing checking: council S106
schedules and the annual infrastructure funding statement. The same fairness rules apply
(section 9.3): figures and statuses are the council's own, dated and linked, in neutral
words. The site makes no judgement that anyone has failed to pay, spend or enforce.
Needs its own plan and owner decisions before any work starts.

## 13. Decisions for the owner

Decided on 13 December 2026; see docs/adr/0003-owner-decisions.md.

- **D1 Data licence:** ODbL 1.0 (decided). OpenStreetMap footprints can be merged in later
  without a licence clash.
- **D2 Code licence:** Apache-2.0 as in OEVM (decided).
- **D3 Comparison groups:** keep "Customers only" and "Public land run by others" on the
  map, clearly labelled (decided). The map and list must have a filter that hides
  "Customers only" spaces, so visitors can see only spaces that are free to enter (task 6).
- **D4 Seed list:** no hand-picked list (decided). Claude and the discovery workflows find
  candidates; each still needs primary sources before it is published (task 5).
- **D5 Name:** "UK-POPS" for now (decided); Claude to suggest alternatives.
- **D6 Custom domain:** later, optional (needed only for `security.txt` to count).
- **D7 Request gap:** at least 5 seconds between requests to council sites (decided).
- **D8 S106 tracker:** part of UK-POPS, as a later phase (decided; Phase 5, docs/adr/0004).
- **D9 Public open spaces:** list open spaces on council land too, with a different pin, and
  show when ownership is unknown (decided 13 December 2026; docs/adr/0007).

## 14. Glossary (plain English, for the About page)

- **POPS (privately owned public space):** a place the public can use that is owned or run
  by a private organisation, often under rules set by the owner.
- **Section 106 agreement:** a legal agreement between a council and a developer, made when
  planning permission is granted, that can require things like keeping a space open to the
  public. Named after section 106 of the Town and Country Planning Act 1990.
- **Unilateral undertaking:** a similar promise made by the developer alone.
- **Planning condition:** a rule attached to a planning permission.
- **Decision notice:** the council's letter granting or refusing permission, listing the
  conditions.
- **Strategic regeneration framework (SRF):** a council-approved plan for how an area should
  change; it guides decisions but does not itself give anyone rights.
- **Public highway:** a road or path the public has a legal right to pass along; councils
  maintain many of them.
- **Permissive access:** the owner lets people in, but no law or agreement found requires it,
  so it can change.
- **Local planning authority:** the council that decides planning applications.

## 15. Sources checked

Research on 10 and 13 December 2026 (some pages read as stored copies the day before).

- London Plan 2021, Policy D9:
  https://www.london.gov.uk/programmes-strategies/planning/london-plan/the-london-plan-2021-online/chapter-3-design
- Horizon 22 free tickets as a planning condition (IanVisits):
  https://www.ianvisits.co.uk/articles/horizon-22-londons-highest-viewing-gallery-opens-next-month-65172/
- Manchester Local Plan (Publication Draft, Regulation 19, 2026), Policy D3 on pages 193 to 195:
  https://www.manchester.gov.uk/__data/assets/pdf_file/0024/185118/Manchester-local-Plan-Publication-Draft-Reg-19-Consultation-2026-140826comp.pdf
- Developer agreement dataset: https://www.planning.data.gov.uk/dataset/developer-agreement;
  Manchester's entry:
  https://provide.planning.data.gov.uk/organisations/local-authority:MAN/developer-agreement/overview
- Manchester S106 Schedule of Agreements (October 2023 version):
  https://democracy.manchester.gov.uk/documents/s42503/Appendix%202%20Schedule%20of%20Agreements.pdf
- Manchester Public Access copyright notice: https://www.manchester.gov.uk/planning/publicaccess
- Salford Public Register:
  https://www.salford.gov.uk/planning-building-and-regeneration/planning-applications/view-or-comment-on-a-planning-application
- PlanIt API and acknowledgements: https://www.planit.org.uk/api/ and
  https://www.planit.org.uk/acknowledgements/
- MMU paper (Kanellopoulou, Ntounis and Millington, 2025): https://e-space.mmu.ac.uk/640774
- Guardian, 2017, London map and other cities declining: reported at
  https://www.theguardian.com/cities/2017/jul/24/revealed-pseudo-public-space-pops-london-investigation-map
  and https://www.theguardian.com/cities/2017/sep/26/its-really-shocking-uk-cities-refusing-to-reveal-extent-of-pseudo-public-space
- Confidentials POPS series (late 2018):
  https://confidentials.com/manchester/public-v-private-the-war-over-manchesters-squares-and-parks
- CityCo POPS Forum: https://cityco.com/?p=32793
- Mayfield ownership (Place North West):
  https://www.placenorthwest.co.uk/manchester-greenlights-nearly-1000-homes/
- Castlefield Viaduct ownership: https://en.wikipedia.org/wiki/Castlefield_Viaduct and
  https://nationalhighways.co.uk/our-work/historical-railways-estate/project-profiles/castlefield-viaduct/
- Viadux 2 podium terrace (Simpson Haugh): https://simpsonhaugh.com/projects/viadux-phase-2
- Viadux tram stop lift and stairs (Place North West): https://www.placenorthwest.co.uk/?p=467845
- The Lighthouse, top-floor public restaurant (Construction Review):
  https://constructionreviewonline.com/plans-for-the-lighthouse-at-great-jackson-street-tallest-structure-outside-of-london-unveiled/
- PECR Schedule A1: https://www.legislation.gov.uk/uksi/2003/2426/schedule/A1
- ICO guidance on storage and access technologies (final, 29 April 2026):
  https://ico.org.uk/for-organisations/guide-to-pecr/cookies-and-similar-technologies/
- Equality Act 2010, section 29: https://www.legislation.gov.uk/ukpga/2010/15/section/29
- WCAG 2.2, Understanding 2.5.7 Dragging Movements:
  https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html
- OpenFreeMap privacy and terms: https://openfreemap.org/privacy/ and https://openfreemap.org/tos/
- GitHub Pages data collection:
  https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages
- Dependabot options:
  https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference
- Dependabot updates SHA pins and their version comments:
  https://github.blog/changelog/2022-10-31-dependabot-now-updates-comments-in-github-actions-workflows-referencing-action-versions/
- Default Dependabot cooldown:
  https://github.blog/changelog/2026-07-14-dependabot-version-updates-introduce-default-package-cooldown/
- SHA pinning policy:
  https://github.blog/changelog/2025-08-15-github-actions-policy-now-supports-blocking-and-sha-pinning-actions/
- OEVM, the sister project (patterns reused): https://github.com/MCRDavid/OEVM

## 16. First session prompt

Paste this into the first session, with `UK-POPS-starter.zip` attached if the repository is
still empty.

```text
I'm starting UK-POPS, a free public map and directory of privately owned public spaces (POPS) in the UK, beginning with Manchester and Salford. You're working in my public repository MCRDavid/UK-POPS. I'm a hobbyist, not a professional developer.

Read first:
1. docs/BLUEPRINT.md (the plan), CLAUDE.md (the rules), docs/PROGRESS.md (the log) and docs/GITHUB_SETTINGS.md.
2. My sister project OEVM (public: https://github.com/MCRDavid/OEVM; clone it read-only). Reuse its patterns, not its charger code: docs/adr/0008-map-front-end.md, docs/PRIVACY_AND_COOKIES.md, .pre-commit-config.yaml, .github/workflows/ci.yml and deploy.yml, pipeline/build_site.py, SECURITY.md and .github/ISSUE_TEMPLATE/.

Task 0, only if the repository is still empty: unpack the attached UK-POPS-starter.zip at the repository root, check the files, and push them as the first commit on main. That is the only push to main. If it's refused, stop and tell me why. If the zip isn't attached, ask me for it.

Then do blueprint tasks 1 to 3 (section 12): scaffold and CI, schema and validator, site skeleton and deploy. Give each task its own branch and pull request, stacked on the previous one until I've merged it.

Rules for this session:
- Commit and push after every working step and before anything long. Update docs/PROGRESS.md at the end of each task.
- Never push to main after task 0, and never merge your own pull requests.
- Pin every action to a full commit SHA with its version in a comment, looked up on the day. Never type a SHA, URL, reference number, code or date from memory; write "unknown" or "needs checking" instead.
- No cookies and nothing stored on visitors' devices. OpenFreeMap is the only outside host, and tests never contact it.
- WCAG 2.2 AA. British English, plain English, no em dashes.
- Apache-2.0 for the code, as in OEVM. Don't add a data licence or any real space data yet.
- If anything in the blueprint is wrong or out of date, tell me and note it in docs/PROGRESS.md rather than working round it.

When task 3 is done, stop and tell me: what's done, the pull request links, the site address, any GitHub settings I need to change, and the decisions in blueprint section 13.
```

## Caveats: not verified

- Whether Castlefield Viaduct's phase 2 has opened (the National Trust aimed for summer 2026).
- Whether Manchester has published an S106 schedule newer than October 2023.
- PlanIt's terms for reusing its records (none stated).
- Whether GitHub Pages sets any cookie on `github.io` (check after the first deploy).
- The planning agreement legislation for Scotland and Northern Ireland.
- The Highways Act 1980 section 36 list of streets (named from memory, not re-read).
- Section 29A of the Copyright, Designs and Patents Act 1988 (text and data analysis for
  non-commercial research) and how it applies here (named from memory, not re-read).
- That the Guardian URLs above still resolve (they were seen in other sites' reports).
