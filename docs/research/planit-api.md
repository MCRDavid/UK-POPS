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

## Terms

No licence is stated for the records (blueprint section 4). The API page points to the
acknowledgements page for copyright statements. So, as the blueprint says: discovery only,
never committed, never published, never cited as evidence. Leads link to the council's own
page (`url`).

## Not known yet (needs checking on the first run)

- Whether `auth=Manchester` and `auth=Salford` are the right area names. The first run
  reports the total for each, so a zero total shows a wrong name.
- PlanIt's numeric rate limit (the FAQ was not read).
