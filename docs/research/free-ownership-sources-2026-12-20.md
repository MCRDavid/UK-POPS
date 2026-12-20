# Free ways to find who owns a space (20 December 2026)

The owner asked on 20 December 2026 whether we can show ownership without buying a Land
Registry title register for every space, and whether a planning applicant that is not the
council could be treated as a sign of private ownership. These notes record what was read
on 20 December 2026. Items marked "needs checking" were not confirmed from the primary page.

## HM Land Registry: UK companies that own property in England and Wales (formerly CCOD)

- Guidance: https://www.gov.uk/guidance/hm-land-registry-commercial-and-corporate-ownership-data
  (read 20 December 2026). A list of freehold and leasehold registered titles in England and
  Wales whose registered owner is not a private individual. Free, but you must create an
  account and accept a licence on the "Use land and property data" service.
- Dataset page: https://use-land-property-data.service.gov.uk/datasets/ccod and technical
  specification https://use-land-property-data.service.gov.uk/datasets/ccod/tech-spec.
  Both refused requests from the Claude cloud ("Request Rejected", 20 December 2026), so the
  field list below comes from a search engine summary of the specification and needs
  checking: title number, tenure, property address, proprietor name, proprietorship
  category (which includes "Corporate Body" and "Local Authority"), company registration
  number, proprietor address.
- Licence terms for republishing derived facts: needs checking. The licence page
  (https://use-land-property-data.service.gov.uk/datasets/ccod/licence/view) could not be read.
- Limits: it is keyed by title number and property address, not by map shape. A square
  rarely has its own address; the title that covers it may carry a building's address.
  Land owned by private individuals and charities is not in it. Unregistered land (common
  for old council land) is not in it.

## HM Land Registry: INSPIRE Index Polygons

- https://www.gov.uk/inspire-index-polygons-spatial-data (read 20 December 2026). Free shapes
  of freehold registered titles, updated monthly, GML files, Open Government Licence with an
  HM Land Registry and Ordnance Survey acknowledgement. Each shape has an INSPIRE ID, not a
  title number, and no owner.
- So the shapes can show that a space sits inside one registered freehold, but not whose it
  is. Linking a shape to a title number for free (for example on HM Land Registry's own map
  search) needs checking.

## Council land registers (Local Government Transparency Code)

- Manchester: "Local Authority Land" dataset, listed on the council's transparency page with
  an Open Government Licence; metadata for 2018 and 2019 found
  (https://www.manchester.gov.uk/directory_record/526905/local_authority_land_metadata,
  read 20 December 2026 via search summary). Fields include site name, address, easting and
  northing, ward, tenure. Whether a current file exists needs checking.
- Salford: "Land and property assets (Transparency Code)" CSV on data.gov.uk
  (https://www.data.gov.uk/dataset/land-and-property-assets-transparency-code, read
  20 December 2026 via search summary), last updated December 2019; excludes highways and
  council housing. Needs checking for a newer file.
- These can confirm that a council owns or holds an interest in a site, which is the
  "council owned" colour, from a primary council source at no cost.

## Planning applicant as a sign of ownership

- An applicant does not have to own the land. The application form has an ownership
  certificate (A to D) where the applicant says who owns the land and who was notified.
  Certificate A means the applicant says it is the sole owner. Where the certificate is
  published on the council register, it is a far stronger free source than the applicant's
  address. Needs checking per council whether certificates are published (they are part
  of the application form, which some registers redact or withhold).
- Pitfalls of "applicant not the council, so private": the council may own the freehold
  and grant a long lease to a developer (common in city centre regeneration); developers
  often hand finished public realm to a management company or the council; an applicant
  can be a partnership in which the council is a partner. So it is shown as "likely", with
  the reason in words, never as a confirmed owner.
- Organisations only: when the applicant is a private individual, we record only "the
  applicant is not a public body", never the name or address.

## Section 106 agreements

- A section 106 agreement can only be made by a person "interested in land" (section 106(1)
  of the Town and Country Planning Act 1990; wording to be checked on legislation.gov.uk
  before it is quoted on the site). So the parties to a signed agreement, other than the
  council, hold an interest in the land when it was signed: the freeholder, a long
  leaseholder or a lender. Where the agreement's recitals say which party owns the
  freehold, that is a document naming the owner at that date.

## What the registers publish (checked 20 December 2026)

- Manchester's register lists ownership certificates as files, for example a file named
  "Certificate B ... _Redacted.pdf" on application 143404/FO/2025. The Planning Portal form
  inside prints the chosen certificate as "Certificate Of Ownership - Certificate X".
- Salford's register lists redacted application forms ("ApplicationFormRedacted.pdf", on
  application 22/79440/FUL).
- The registers' "Applicant" field is often a contact person, not the organisation, and
  shows no address. So a residential or business address cannot be read from it.
- Manchester's own website showed a bot check to automated access, and Salford's land and
  property transparency dataset on data.gov.uk had no file to download, so council land
  lists are not used for now.

## What this suggests

1. Cheapest strong evidence: the ownership certificate on the application form.
2. Council land registers for "council owned".
3. CCOD by title or address for company and local authority owners, once the owner has an
   account and the licence terms are checked.
4. Applicant type as a fallback, labelled "likely".
