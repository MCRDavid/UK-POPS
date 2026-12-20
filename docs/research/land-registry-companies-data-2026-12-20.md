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

## Licence (still needs checking)

The licence page could not be read from the cloud. A search engine summary (20 December
2026, not the primary page, so needs checking) says the licence:
- requires the statement "Information produced by HM Land Registry" when the information is
  used or published, with the source and dates;
- does not allow sub-licensing except through an "End User Licence".
Whether it allows publishing company owner names derived from the file under the
project's ODbL dataset is not known. The owner must read the licence when agreeing to it
(the service shows it before download) and the facts that matter go in DATA_LICENCES.md
before any owner from this file is shown on the site. Until then, owners found this way
stay leads and a space gets its owner from a primary document (for example a section 106
agreement), as before.

The gov.uk guidance page
(https://www.gov.uk/guidance/hm-land-registry-commercial-and-corporate-ownership-data, read
20 December 2026) gives no licence terms. HM Land Registry's "Public data" page
(https://www.gov.uk/government/publications/hm-land-registry-data/public-data, read
20 December 2026) lists this dataset as "available free under licence", not under the Open
Government Licence.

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
