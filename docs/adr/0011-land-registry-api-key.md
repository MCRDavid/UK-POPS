# ADR 0011: Download the Land Registry companies file with the owner's API key

Date: 20 December 2026. Status: proposed (waiting for the owner's choice on a second
Actions secret).

## Context

The owner asked on 20 December 2026 for HM Land Registry's "UK companies that own property
in England and Wales" file to be used to find owners. The file is about 1.6 GB and needs a
free account. The service's website refuses the Claude cloud, but its API answers and needs
only the API key that comes with the account
(docs/research/land-registry-companies-data-2026-12-20.md). CLAUDE.md allowed only one
secret.

## Decision (proposed)

- The owner creates the account, agrees to the licence and stores the key as the Actions
  secret `UKPOPS_LAND_REGISTRY_API_KEY`. Claude never sees the key.
- The "Find owners" workflow, run by hand, downloads the newest full file, keeps only M
  postcodes, lists titles near each space and any title numbers given, deletes the file
  and keeps the lead lists as a 3-day artifact.
- Results stay leads. The licence (read 20 December 2026) does not fit republishing owner
  names under ODbL, so an owner goes on the site only from a primary document we can cite,
  such as a section 106 agreement or ownership certificate.

## Other options

- The owner downloads the file and runs `leads.ccod_fetch --zip` on their own computer:
  no new secret, but a large download and a command each month.
- Leave the data unused for now.
