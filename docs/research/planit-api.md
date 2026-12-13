# PlanIt API notes

Read on 13 December 2026 through a web fetch tool (stored copies: the API page retrieved
13 December 2026 16:21 UTC, the data dictionary 13 December 2026 09:01 UTC). Re-check
before relying on anything here; the API page says the spec "may be subject to further
change".

Pages:
- API: https://www.planit.org.uk/api/
- Data dictionary: https://www.planit.org.uk/dictionary/
- FAQ: https://www.planit.org.uk/faq/ (not read)
- Acknowledgements: https://www.planit.org.uk/acknowledgements/ (not re-read)

## Searching applications

- `https://www.planit.org.uk/api/applics/{fmt}?{query}`, where `fmt` is csv, geojson,
  georss, json or tsv.
- Useful parameters: `auth` (name or numerical id of the area), `bbox` (west, south, east,
  north), `search` (searches `description` and some type and status fields; quoted words
  are phrases, `or` is OR, a leading dash is NOT), `start_date`, `end_date`, `recent`,
  `app_state`, `pg_sz` (default 300), `page` or `index`, `sort`, `select`.
- JSON response: `records`, `from`, `to`, `total`, `secs_taken`. A page with exactly
  `pg_sz` records may not be the last; compare `to` with `total`.
- Limits: at most 5000 results per request and 1000 kB per response.
- Errors: 429 when there are too many requests in a row, with the wait in the message or
  a `Retry-After` header (no number given); 403 if the address is blocked or the
  User-Agent is invalid; 400 with an `error` field for other problems, including queries
  over 45 seconds.

## Record fields used by the lead finder

`name` (UK-wide unique name), `uid`, `reference`, `area_name`, `address`, `description`,
`url` (the council's own page), `link` (PlanIt's page), `start_date`, `decided_date`,
`app_state` (Undecided, Permitted, Conditions, Rejected, Withdrawn, Referred, Unresolved,
Other), `location_x` (longitude), `location_y` (latitude).

## Filtering by change (API page and data dictionary, stored copies, read 13 December 2026)

- `last_different`: when PlanIt last found the council's page for the application had
  changed. `last_changed`: when PlanIt's own record last changed (includes derived
  fields). `last_scraped`: when PlanIt last checked, not when anything changed.
- `n_documents`: number of documents for the application. PlanIt refused it in `select`
  on 13 December 2026 (HTTP 400, "column planapplics.n_documents does not exist"), so the
  finder no longer asks for it; changes are spotted by `last_different` alone.
- Filters: `different`, `different_start` and `different_end` work on `last_different`;
  `changed`, `changed_start` and `changed_end` on `last_changed`. When `different` (days)
  is given, `different_start` and `different_end` are ignored.
- The finder uses `different_start` with the date a search last finished, and compares
  `last_different` and `n_documents` with what it saw before to mark a lead new, updated
  or unchanged. Date format for `different_start` assumed to be YYYY-MM-DD like
  `start_date`: needs checking on the first incremental run.

## Other sources checked

- planning.data.gov.uk "Planning application" dataset (stored copy, 17:17 UTC 13 December
  2026): marked "incomplete and is not yet ready for use", 0 records, no providers. Not
  usable yet.
- Council registers: Manchester and Salford both use an "Arcus BE" public register
  (addresses in data/councils/). No public API was found for either; needs checking.
  Manchester's democracy site refused automated clients (HTTP 403, and a bot check in a
  browser) on 13 December 2026.

## Terms

No licence is stated for the records (blueprint section 4). The API page points to the
acknowledgements page for copyright statements. So, as the blueprint says: discovery only,
never committed, never published, never cited as evidence. Leads link to the council's own
page (`url`).

## Acceptable use (FAQ, read 13 December 2026 through a web fetch tool)

https://www.planit.org.uk/faq/ says, for automated use of `/api/applics`:
- one request a minute is safe; leave at least 60 seconds between requests, with
  adaptive backoff that honours `Retry-After`;
- run overnight, 18:00 to 06:00;
- no more than 300 requests a day;
- put a fixed identifier with a contact email address in the User-Agent; requests without
  a valid User-Agent, or too many in a day, may be blocked.

## First run (13 December 2026, workflow run 49147765265)

With 5 seconds between requests, PlanIt answered HTTP 429 after 13 requests. Manchester
totals: "public realm" 284, "public square" 20, "public access" 1, walkway 55, terrace
555 (mostly terraced houses, so the keyword is too broad). Salford was not reached. The
finder now waits 60 seconds, asks for bigger pages, caps each run and uses narrower terrace
phrases.

## Not known yet (needs checking on the first run)

- Whether `auth=Manchester` and `auth=Salford` are the right area names. The first run
  reports the total for each, so a zero total shows a wrong name.
- PlanIt's numeric rate limit (the FAQ was not read).
