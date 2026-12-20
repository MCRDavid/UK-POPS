# Can our own facts carry a different licence from the OpenStreetMap parts? (20 December 2026)

The owner asked on 20 December 2026 whether the data we add could be licensed for
non-commercial use only, while points and outlines from OpenStreetMap (ODbL 1.0) stay
ODbL. General information, not legal advice.

## Sources read on 20 December 2026

- ODbL 1.0, https://opendatacommons.org/licenses/odbl/1-0/ : section 1.0 defines a
  "Collective Database" (the Database unmodified, as part of a collection of independent
  databases) and a "Derivative Database" (a database based on the Database, including an
  adaptation or arrangement). Section 4.4 a: a Derivative Database used publicly must be
  under ODbL or a compatible licence. Section 4.5 a: a Collective Database does not have to
  be under ODbL, though ODbL still applies to the OpenStreetMap part.
- OSM Foundation, Collective Database Guideline,
  https://osmfoundation.org/wiki/Licence/Community_Guidelines/Collective_Database_Guideline_Guideline :
  OpenStreetMap and other data form a Collective Database when, for each kind of data in
  an area, the data is either all from OpenStreetMap or all from elsewhere. Cases it
  covers: the datasets do not reference each other; other data fully replaces one kind of
  data; other data adds something OpenStreetMap lacks. Its example: your own phone numbers
  linked to OpenStreetMap restaurants by reference "are not subject to share-alike".
  Mixing OpenStreetMap and other data for the same property in the same area is not
  covered, and a database merged and deduplicated with OpenStreetMap data "may be subject
  to the ODbL share-alike terms". It is a community guideline, not part of the licence.
- OSM Foundation, Substantial Guideline,
  https://osmfoundation.org/wiki/Licence/Community_Guidelines/Substantial_-_Guideline :
  under 100 features, one-off, in an area of up to about 1,000 people, is insubstantial;
  repeated small extractions count as one big one. Our extractions are repeated and cover
  two cities, so we should not rely on this.

## What it means for UK-POPS

- Our own facts (names, owner types, access basis, hours, summaries, sources) are not
  from OpenStreetMap. Linking a space to an OpenStreetMap way by its id is a reference,
  like the phone number example. So they can carry their own licence if they are kept as
  a separate, independent database.
- Outlines are already separate files (data/outlines) drawn only from OpenStreetMap or site
  visits. Those from OpenStreetMap stay ODbL.
- The problem is the point: some spaces are placed at an OpenStreetMap (Nominatim) point
  and others at a postcode centre or by hand. That mixes both sources in one property in
  the same area, which the guideline does not cover. To make the split safe, OpenStreetMap
  points would move out of the space files into the ODbL layer (with the space file keeping
  only the OpenStreetMap id as a reference), or every point in the space files would come
  from a non-OpenStreetMap source (postcodes.io is Open Government Licence, which allows
  any licence with attribution).
- Result if done: two downloads. "Space facts" under the licence the owner chooses (for
  example CC BY-NC 4.0), and "OpenStreetMap geometry" under ODbL 1.0. The site can show
  both together (a Produced Work, section 4.5 b).
- Costs: a non-commercial licence is not "open" under the Open Definition, so some open
  data users and portals would not reuse it; it changes decision D1 (ODbL, ADR 0003);
  the schema, build, downloads and data licences page need changes.
