# ADR 0011: Download the Land Registry companies file with the owner's API key

Date: 20 December 2026. Status: decided (the owner chose the API key route and saved the
key as an Actions secret on 20 December 2026).

## Context

The owner asked on 20 December 2026 for HM Land Registry's "UK companies that own property
in England and Wales" file to be used to find owners. The file is about 1.6 GB and needs a
free account. The service's website refuses the Claude cloud, but its API answers and needs
only the API key that comes with the account
(docs/research/land-registry-companies-data-2026-12-20.md). CLAUDE.md allowed only one
secret.

## Decision

- The owner creates the account, agrees to the licence and stores the key as the Actions
  secret `UKPOPS_LAND_REGISTRY_API_KEY`. Claude never sees the key.
- The "Find owners" workflow, run by hand, downloads the newest full file, keeps only M
  postcodes, lists titles near each space and any title numbers given, deletes the file
  and keeps the lead lists as a 3-day artifact.
- The owner decided on 20 December 2026 how the file is used: only inside Claude research
  sessions, to confirm whether a space is privately owned, council owned or another kind
  of owner, to find leads for other spaces, and to help place a map point. Nothing from the
  file is published directly: no proprietor names, no addresses, no rows. Locations are
  confirmed from other sources, and owner names shown on the site come from primary
  documents we can cite (for example a section 106 agreement or ownership certificate).
  No separate licensed layer is needed on that basis.
- When an owner type is confirmed with help from the file, the space's sources still cite a
  primary document where one exists, and DATA_LICENCES.md keeps HM Land Registry's
  attribution (clause 5) because the Information is used.

## Other options

- The owner downloads the file and runs `leads.ccod_fetch --zip` on their own computer:
  no new secret, but a large download and a command each month.
- Leave the data unused for now.

## Attribution (owner's instruction, 20 December 2026)

Wherever the file has been used, the site shows HM Land Registry's clause 5 statement. A
space records the check as a source of kind `land_registry` (the dataset page as its
address, the date checked), and its page then shows "Information produced by HM Land
Registry. © Crown copyright" with the year checked. The data licences page carries the
same statement. The owner also asked for the data we add to be licensed for
non-commercial use only; that is a separate decision (it would change D1, ODbL).
