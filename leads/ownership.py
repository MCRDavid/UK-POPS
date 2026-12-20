"""Point at who owns a site, in ownership certificates and section 106 agreements.

Used by leads.documents for files that leads.register flags as an ownership certificate,
an application form or a legal agreement (docs/research/free-ownership-sources-2026-12-20.md).

- **Ownership certificate** (part of a planning application form; Development Management
  Procedure Order 2015). Certificate A means the applicant says it is the only owner of
  all the land; B that it gave notice to the other owners, who are listed; C and D that
  some or all owners could not be found. This reads which certificate it is and, for B,
  the organisations named as owners.
- **Section 106 agreement:** only a person with an interest in the land can make one, so
  the parties other than the council are usually the owner, a long leaseholder or a
  lender. This reads the organisations named between "BETWEEN" and the recitals, and
  sentences that say who is the registered proprietor or freehold owner.

Organisations only (CLAUDE.md): a name is kept only if it ends like an organisation's
(Limited, LLP, Council, University and so on). Sentences pass through
leads.documents.scrub first. Everything here is a lead for a person to check in the
document itself; nothing is evidence on its own.
"""

import re

# A name that ends like an organisation's. A person's name never matches, because it has
# none of these endings.
SUFFIX = (
    r"(?:Limited|LIMITED|Ltd\.?|LTD\.?|LLP|PLC|plc|LP|S\.?[aA]\.?[rR]\.?[lL]\.?|"
    r"Council|COUNCIL|University|UNIVERSITY|Trust|TRUST|Partnership|PARTNERSHIP|"
    r"Association|Corporation|Authority|Homes England|Bank|BANK)"
)
WORD = r"(?:[A-Z][\w&'.\-]*|[0-9][\w.\-]*|&|\([A-Z0-9][\w ]*\))"
ORGANISATION = re.compile(
    rf"\b({WORD}(?:[ \t]+(?:{WORD}|and|of|the|for))*?[ \t]+{SUFFIX}(?:[ \t]+{SUFFIX})*)(?![\w])"
)
NOT_PARTIES = re.compile(
    r"^(?:The\s+)?(?:Planning Portal|Town and Country|Land Registry|Local Planning Authority)",
    re.I,
)
# Planning Portal forms print the chosen certificate as "Certificate Of Ownership -
# Certificate B". Their notes also mention other letters, so that heading comes first,
# then the file's description, and only then any "Certificate X" in the text.
CERTIFICATE_HEADING = re.compile(
    r"Certificate\s+of\s+Ownership\s*[-\u2013:]?\s*Certificate\s+([ABCD])\b", re.I
)
CERTIFICATE = re.compile(r"\bCertificate\s+([ABCD])\b", re.I)
# On certificate B, each owner's name follows a label such as "Name of Owner/Agricultural
# Tenant:" or "Owner's name". Only the few lines after it are read, so the applicant's and
# agent's details elsewhere on the form are not taken for owners.
OWNER_LABEL = re.compile(r"Name of Owner|Owner'?s name", re.I)
OWNER_LINES = 3
BARE_NAME = re.compile(r"^\s*Name\b:?")
PARTIES_START = re.compile(r"\bBETWEEN\b|\bPARTIES\b|\bBY:", re.I)
# Each party is numbered "(1)", "(2)" and so on, and usually ends with its role in the
# agreement, such as (the "Owner").
PARTY_NUMBER = re.compile(r"\(\d{1,2}\)")
ROLE = re.compile(r"\(the\s+[\"\u201c]([A-Z][\w ]{1,30})[\"\u201d]\)")
PARTIES_END = re.compile(
    r"\bWHEREAS\b|\bRECITALS\b|\bBACKGROUND\b|\bIT IS (?:HEREBY )?AGREED\b|\bNOW THIS DEED\b|"
    r"\bOPERATIVE PROVISIONS\b",
    re.I,
)
OWNER_SENTENCE = re.compile(
    r"registered proprietor|freehold owner|owner of the freehold|proprietor of the freehold|"
    r"freehold (?:interest|title)|is the owner of|are the owners of|leasehold (?:interest|title)",
    re.I,
)
CERTIFICATE_MEANING = {
    "A": "applicant says it is the only owner of all the land",
    "B": "applicant gave notice to the other owners",
    "C": "applicant could find only some of the owners",
    "D": "applicant could not find any of the owners",
}
PARTY_PAGES = 3


def organisations(text: str) -> list[str]:
    found = []
    # One line at a time, so a name never runs on from the line before.
    lines = re.split(r"[\n;]|\(\d+\)|\((?:company|incorporated)[^)]*\)", text)
    for match in (m for line in lines for m in ORGANISATION.finditer(line)):
        name = re.sub(r"^(?:and|the|of|&)\s+", "", match.group(1).strip(" ,.;"), flags=re.I)
        if len(name) > 3 and not NOT_PARTIES.search(name) and name not in found:
            found.append(name)
    return found


def certificate(pages: list[str], description: str = "") -> str:
    """The certificate letter: the form's heading, else the file's description, else any
    mention in the text."""
    for pattern, texts in (
        (CERTIFICATE_HEADING, pages),
        (CERTIFICATE, [description]),
        (CERTIFICATE, pages),
    ):
        for text in texts:
            match = pattern.search(text)
            if match:
                return match.group(1).upper()
    return ""


def owners_on_certificate(pages: list[str]) -> list[str]:
    """Organisations named just after an owner label on certificate B. Older forms label
    each owner only "Name", so after the certificate's heading a bare "Name" counts too."""
    named: list[str] = []
    seen_heading = False
    for text in pages:
        lines = text.splitlines()
        for index, line in enumerate(lines):
            seen_heading = seen_heading or bool(CERTIFICATE_HEADING.search(line))
            label = OWNER_LABEL.search(line) or (seen_heading and BARE_NAME.search(line))
            if label:
                after = line[label.end() :]
                chunk = "\n".join([after, *lines[index + 1 : index + 1 + OWNER_LINES]])
                named += [n for n in organisations(chunk) if n not in named]
    return named


def parties(pages: list[str]) -> list[str]:
    """Organisations named as parties near the start of an agreement, each with its role
    in the agreement where one is given, such as "Example Limited (Owner)"."""
    text = "\n".join(pages[:PARTY_PAGES])
    start = PARTIES_START.search(text)
    if not start:
        return []
    end = PARTIES_END.search(text, start.end())
    segment = text[start.end() : end.start() if end else start.end() + 3000]
    named: list[str] = []
    for entry in PARTY_NUMBER.split(segment):
        role = ROLE.search(entry)
        for name in organisations(ROLE.sub("", entry))[:1]:
            label = f"{name} ({role.group(1)})" if role else name
            if label not in named:
                named.append(label)
    return named


def owner_sentences(pages: list[str], limit: int = 5) -> list[tuple[int, str]]:
    """(page number, sentence) for sentences that say who owns the land."""
    found = []
    for number, text in enumerate(pages, start=1):
        flat = re.sub(r"\s+", " ", text)
        for match in OWNER_SENTENCE.finditer(flat):
            start = max(flat.rfind(". ", 0, match.start()) + 2, match.start() - 200)
            end = flat.find(". ", match.end())
            end = len(flat) if end == -1 else min(end + 1, match.end() + 200)
            found.append((number, flat[start:end].strip()))
            if len(found) >= limit:
                return found
    return found


def facts(pages: list[str], kind: str, description: str = "") -> list[dict]:
    """What a file says about ownership: rows with topic, page and detail."""
    rows: list[dict] = []
    if kind == "ownership certificate or application form":
        letter = certificate(pages, description)
        if letter:
            rows.append(
                {
                    "topic": f"certificate {letter}",
                    "page": "",
                    "detail": CERTIFICATE_MEANING[letter],
                    "organisations": "",
                }
            )
            if letter == "B":
                named = owners_on_certificate(pages)
                rows.append(
                    {
                        "topic": "owners given notice",
                        "page": "",
                        "detail": "organisations named on the certificate (people left out)",
                        "organisations": "; ".join(dict.fromkeys(named)),
                    }
                )
    if kind == "legal agreement":
        named = parties(pages)
        if named:
            rows.append(
                {
                    "topic": "parties to the agreement",
                    "page": "",
                    "detail": "organisations named as parties (people left out)",
                    "organisations": "; ".join(named),
                }
            )
    # Forms define "owner" in their notes, so owner sentences are read in agreements only.
    if kind == "legal agreement":
        for number, sentence in owner_sentences(pages):
            rows.append(
                {
                    "topic": "who owns the land",
                    "page": number,
                    "detail": sentence,
                    "organisations": "; ".join(organisations(sentence)),
                }
            )
    return rows
