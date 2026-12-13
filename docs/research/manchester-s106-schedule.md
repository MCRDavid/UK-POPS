# Manchester's S106 obligations schedule

Read 13 December 2026 from a copy the owner downloaded by hand, because the council's
democracy site refuses automated clients (HTTP 403, and a bot check in a browser). The
copy is not committed or republished. Link to it on the council's site only:
see `s106_publications` in data/councils/manchester.yaml.

A section 106 agreement is a legal agreement between a council and a developer, made when
planning permission is granted. It can require money (for example for public realm,
meaning streets and spaces open to the public) or other obligations.

## What the file is

- Title: "S106 Obligations Schedule 2022". Version line dated 3 October 2023. 42 pages.
- So it may be out of date. Whether a newer schedule exists needs checking.
- Organised by ward, with a contents page. Columns: Application, Location, Obligations,
  Trigger, Required, Received, Balance, Account No, Status, Notes.

## What the reader found (leads/s106_schedule.py, 13 December 2026)

- 129 agreement records in all. 33 mention public realm, public access, walkways,
  management plans or similar, most in the city centre wards (Deansgate 5, Piccadilly 5).
- Status counts across all 129 records: Funds Committed (Spend Commenced) 28, Viability
  Appraisal 27, Trigger Not Met 25, blank 14, Pending 14, Funds Committed 13,
  Non-Financial 5, Reserved 2, Balance of Funds Committed 1.
- Records are leads only. Each one still needs the agreement itself, from the planning
  register, before anything is published (blueprint section 3.3).

## What the columns seem to mean

Our reading, not stated in the schedule. Needs checking with the council or its
published guidance before the site relies on it.

- Trigger: the event that makes a payment due, such as commencement (work starting) or
  occupation (people moving in).
- Trigger Not Met: that event has not happened yet, so nothing is due yet.
- Required, Received, Balance: the sum in the agreement, the sum paid, and what seems to
  be left to spend.
- Funds Committed: money received and set aside for a purpose. "Spend Commenced" seems to
  mean spending has started.
- Viability Appraisal: the agreement depends on a later check of the scheme's finances
  (often called clawback, where more affordable housing money is paid if profits rise).
- Non-Financial: obligations that are not money, such as a management plan.

## S106 tracker (blueprint Phase 5)

The owner suggested (13 December 2026) checking whether S106 agreements generally, not
only for public spaces, were collected, spent, carried out or enforced. Councils in
England also publish an annual infrastructure funding statement with S106 totals, which
could be a starting source (needs checking for Manchester and Salford). Not part of the
current work; the owner decided on 13 December 2026 to add it to UK-POPS later (ADR 0004).
