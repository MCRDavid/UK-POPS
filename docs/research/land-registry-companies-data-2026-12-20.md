# HM Land Registry "UK companies that own property" data: getting it (20 December 2026)

The owner asked on 20 December 2026 for the Land Registry company ownership data to be
used. The full file is 1.59 GB (figure from the dataset page as the owner pasted it on
20 December 2026), too large to upload to a chat. These notes record what was read on
20 December 2026 and the route built.

## What the Claude cloud can and cannot reach

- Readable with plain requests: https://use-land-property-data.service.gov.uk/api-information
  and https://use-land-property-data.service.gov.uk/api-documentation (read 20 December
  2026).
- Refused with "Request Rejected" (HM Land Registry's web filter) to curl, a headless
  browser and WebFetch: /datasets, /datasets/ccod, /datasets/ccod/licence/view and
  /datasets/ccod/tech-spec (20 December 2026).
- The API itself answered: https://use-land-property-data.service.gov.uk/api/v1/datasets/ccod
  returned HTTP 403 with the JSON error "Access denied: You need to provide your API Key
  to perform this operation" (20 December 2026). So the API host is not blocked; it only
  needs a key. Whether GitHub's runners are let through is not yet known.

## The API (from the API documentation page, read 20 December 2026)

- Base URL https://use-land-property-data.service.gov.uk/api/v1/.
- You create an account, agree to the dataset licence on the service, and get an API key
  "by default". The key goes in the Authorization header of every request.
- `GET /datasets/{dataset_name}` gives the metadata, including a `resources` list with the
  file names (the page's example shows a "Full File" and a "Change Only File", such as
  `CCOD_FULL_2019_09.zip`). The dataset name is `ccod`.
- `GET /datasets/{dataset_name}/{file_name}` gives a download URL valid for 10 seconds.
  It works only once the licence has been agreed ("You have not yet signed the licence for
  this dataset" otherwise).
- 404 with "API Key provided is incorrect or does not exist" means a wrong or expired key.

## Licence (read 20 December 2026)

The owner pasted the licence text from
https://use-land-property-data.service.gov.uk/datasets/ccod/licence/view on 20 December 2026
(the page refuses the Claude cloud). Our summary, not legal advice:

- Clause 1: the "Information" is the dataset, including property address, title number,
  tenure, proprietor names, registration date, correspondence address and price paid.
  Private individuals, overseas companies and charities are not in it.
- Clause 2: a non-exclusive, non-transferable, revocable licence for the "Permitted Use".
  Clause 2.3 keeps fair dealing and other copyright and database right exceptions.
- Clause 3.2: the property addresses come from Ordnance Survey AddressBase Premium (with
  Royal Mail PAF). Without a Public Sector Geospatial Agreement licence, address use must be
  personal or non-commercial, land and property management, or crime prevention and court
  proceedings. Other uses need Royal Mail's permission.
- Clause 3.3: no publishing or selling the Information as a "Standalone Licensed Product Or
  Service" (substantially the Information without added value); no direct marketing to
  proprietors.
- Clause 4.1(e): keep "End-User Records" (names, contact details, IP addresses) of the
  users of any Product, for audit.
- Clause 4.2(a): do not copy, distribute or use the Information other than for the
  Permitted Use, and put that condition in any End-User Licence. Clause 4.2(c): do not
  present out of date Information as current.
- Clause 5: when using or publishing, add "Information produced by HM Land Registry.
  © Crown copyright" with the year, and give the source and dates covered.
- Clause 6: the licence ends automatically on use outside the Permitted Use; on ending,
  all copies and references must be deleted within 48 hours.
- Clause 12: no sub-licensing except through an End-User Licence, with no further
  sub-licensing.

What this means for UK-POPS:
- Using the file privately to find leads fits the licence.
- Republishing owner names taken from the file inside the ODbL dataset does not fit:
  ODbL lets anyone reuse the data for any purpose, but clause 4.2(a) needs every End-User
  bound to the Permitted Use, and clause 4.1(e) needs End-User records that the site's
  no-tracking rules forbid. Clause 6 could also force every derived owner to be removed
  within 48 hours.
- So owners found in the file stay leads. A space's owner is published from a primary
  document we can cite freely (for example a section 106 agreement or ownership
  certificate on the council's register), as before. Showing an owner with HM Land
  Registry as the source would be a separate decision for the owner, with clause 5
  attribution and outside the ODbL dataset.
- The 3-day lead artifact of a public repository can be downloaded by any signed-in GitHub
  user. To keep within clause 4.2(a) and 4.1(f) (keeping the Information secure), the
  workflow deletes the cut-down file before upload and the artifact holds only the short
  lead lists. Whether even those should be in a public artifact is noted for the owner.

## Route built

- `leads/ccod_fetch.py` uses the key (Actions secret `UKPOPS_LAND_REGISTRY_API_KEY`) to
  find the newest full file, download it to a temporary folder, keep only rows with M
  postcodes (all Manchester and Salford postcodes start with M; the area also covers parts
  of neighbouring boroughs) and delete the ZIP. `--zip FILE` filters a file downloaded by
  hand instead, with no key.
- `leads/ccod.py` then lists titles at the postcodes nearest each space, and `--title`
  lists title numbers named in documents (first check: LA95958, Hotspur Press, from the
  section 106 agreement of 29 October 2026).
- The "Find owners" workflow (run by hand) does both and keeps only the lead CSVs as a
  3-day artifact. Artifacts of a public repository can be downloaded by any signed-in
  GitHub user, which is why the cut-down file is deleted before upload and only the short
  lead lists are kept.

## Options discussed with the owner (20 December 2026)

- The owner asked whether a non-commercial licence on our side would fix the conflict, and
  read clause 4.1(e) as covering only our own access. The whole dataset cannot become
  non-commercial, because outlines derived from OpenStreetMap must stay ODbL. A separate
  layer (owner names from this file in their own field and download, under HM Land
  Registry's terms with the clause 5 attribution, no addresses) might fit. Whether site
  visitors count as "End-Users" under clause 4.1(e) is unclear. Suggested next step: ask
  HM Land Registry Data Services in writing before publishing anything from the file.
- The owner (20 December 2026) favours the separate layer. It needs no cookies (static text
  and a download file). GitHub Pages logs visitor IP addresses for security
  (https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages,
  via search summary 20 December 2026), but GitHub holds those logs, not the project, so
  clause 4.1(e) End-User records could not be supplied if visitors count as End-Users.
  A query to HM Land Registry was drafted for the owner to send through
  https://use-land-property-data.service.gov.uk/contact.
