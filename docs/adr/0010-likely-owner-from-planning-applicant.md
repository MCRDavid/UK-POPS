# ADR 0010: Show a likely owner type from the planning applicant

Date: 20 December 2026. Status: decided (the owner asked for this on 20 December 2026 and
chose "confirmed and likely, kept apart" for the map key the same day).

## Context

Every space on the map showed "Owner not yet confirmed", because ADR 0007 said ownership
is never inferred from who applied for planning permission, and confirming an owner
usually means buying a title register from HM Land Registry for each space. The owner
said on 20 December 2026 that any space a planning application or other open document
describes as public realm should go on the map, and that when the applicant is not the
council (a business or a person) the space could be treated as privately owned.

Free sources were checked the same day (docs/research/free-ownership-sources-2026-12-20.md).
A council can own the freehold of land that a developer applies to build on, so "the
applicant is not the council" is a good sign of private ownership, not proof.

## Decision

This replaces the sentence in ADR 0007 that ownership is never inferred from the applicant.

- A space file may say `ownership.how_known: applicant`. The owner type is then only
  likely: `private` when the applicant is a company or a person, `public_body` when the
  applicant is the council or another public body. It names no owner, and it needs an
  ownership source that is a planning document (application, decision notice, committee
  report or section 106 agreement) with its planning reference.
- When the applicant is a person, the file and the site say only that the applicant is not
  a public body. No name or address is recorded (organisations only).
- The map key gets two more owner groups, each with its own colour and a small letter:
  "Likely private" (p, `#9c27b0`) and "Likely council" (c, `#1565c0`), next to the groups
  for owners named in a document (P and C). The space page says in words that the type
  comes from the applicant and that an applicant does not have to own the land.
- A document that names the owner always wins over the applicant. The strongest free
  ones are the ownership certificate on the application form, the parties and recitals of
  a section 106 agreement, and the council's own land register.
- The diamond symbol now reads "Described as public space in a document; what keeps it
  open not yet confirmed", because spaces are listed once a document describes them as
  public realm, before the legal basis is found.

## Consequences

- Most spaces can show a colour other than pink once their applicant is recorded.
- Some "likely private" spaces will be on council freeholds. The wording and the small
  letter keep that a guess, and a correction can be asked for on every page.
- The CSV and GeoJSON downloads gain `ownership_how_known`.
