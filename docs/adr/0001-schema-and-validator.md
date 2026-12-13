# 0001: Schema and validator

Date: 2026-12-13. Status: proposed (in the pull request for blueprint task 2).

Blueprint task 2: Pydantic models for Council, Space, Source, Access, Ownership and
Verification; JSON Schema export with a CI check; `pipeline.validate`; fictional fixtures;
tests for every rule in sections 3.3 and 3.5.

## Decisions

- **Models in `schema/models.py`, cross-file checks in `pipeline/validate.py`.** A model
  checks one file. The validator checks that file names match ids, that each space's
  council has a file, that no date is in the future and that no YAML key is written twice
  (YAML would otherwise keep the last one without saying so).
- **Unknown keys are refused**, so a misspelt field is caught rather than ignored.
- **Which source kinds can prove a legal basis.** Section 3.3 names the evidence in words.
  The validator turns that into source kinds:
  - `planning_obligation`: `s106_agreement` or `unilateral_undertaking`;
  - `planning_condition`: `decision_notice`;
  - `public_highway`: `council_report` or `other` (the council's list of streets, or a
    dedication agreement, has no kind of its own yet);
  - `lease_or_licence`: `council_report`, `committee_report` or `other`.

  Each also needs a `url`, a `clause` (or condition number) and a full `checked` date, and
  the space's verification level must be `document_checked` or `site_checked`. News,
  research, listings, OpenStreetMap and site visits can never prove a legal basis.
  If a primary document does not fit these kinds, change the list here and in the code
  together.
- **Other bases** (`public_land`, `permissive`, `customers_only`) need an access source
  with a web address. `unknown` needs nothing and is shown as "Not yet confirmed".
- **Every source except a site visit needs a web address**, and a full `checked` date.
  Site visits are recorded by month only (section 9.5).
- **Organisations only (rule 4)** cannot be fully checked by a program. The validator
  refuses text with a personal title in front of a name (Mr, Mrs, Ms, Dr, Sir, Cllr and
  similar). Reviewers still check every name.
- **Plain text (rule 5).** HTML tags and Markdown links, emphasis, code and headings are
  refused. Ordinary punctuation, including a lone `<`, is allowed; the build escapes it.
- **Out of date (rule 6)** is a method, `Space.may_be_out_of_date(today)`, true from 18
  months after `last_reviewed`. The site build (task 3 onwards) uses it.
- **Points must fall inside the UK** (longitude -11.5 to 4.5, latitude 48.5 to 61.5, as
  OEVM's map limits), which also catches longitude and latitude written the wrong way round.
- **Unquoted yes and no.** YAML reads them as true and false, so the validator explains
  that `"yes"` and `"no"` need quotes.
- **Council codes** are optional until looked up, but must have the right shape when
  present (for example a letter and eight digits for ONS codes).

## Not done yet

- Real council and space files (tasks 4 and 5).
- A redirect page when a space is renamed (section 3.1).
