"""US Code sections as the US Code site serves them: passages, source credits, notes."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from lxml import etree

from .text import squash


def _local(el) -> str:
    return etree.QName(el).localname if isinstance(el.tag, str) else ""


def _text(el) -> str:
    return squash("".join(el.itertext()))


@dataclass
class Note:
    id: str
    topic: str
    heading: str
    text: str
    origins: list[str]          # quotedContent/@origin: the law provisions the note sets out
    refs: list[str]             # every ref/@href in the note
    quoted: dict[str, str]      # origin → the quoted text


@dataclass
class Amendment:
    year: str | None
    subsecs: list[str]          # [] when the line names no subsection
    refs: list[str]
    text: str
    adds: bool                  # the line says the law added the subsection


@dataclass
class Passage:
    identifier: str
    section: str
    num: str
    heading: str
    level: str                  # section | subsection


@dataclass
class CodeSection:
    identifier: str
    num: str
    heading: str
    status: str | None
    credit_text: str
    credit_refs: list[str]
    enacted_by: str | None      # the law provision that enacted the section as it stands
    original: str | None        # the provision the section is classified from (first credit ref)
    passages: list[Passage] = field(default_factory=list)
    notes: list[Note] = field(default_factory=list)
    amendments: list[Amendment] = field(default_factory=list)


def parse_section(j: dict) -> CodeSection:
    root = etree.fromstring(j["xml"].encode())
    ident = j["identifier"]
    sec = CodeSection(identifier=ident, num=squash(j.get("num") or ""), heading=squash(j.get("heading") or ""),
                      status=j.get("status"), credit_text=squash(j.get("source_credit") or ""),
                      credit_refs=[], enacted_by=None, original=None)
    sec.passages.append(Passage(ident, ident, sec.num, sec.heading, "section"))
    for child in root:
        name = _local(child)
        if name == "subsection" and child.get("identifier"):
            num = next((_text(c) for c in child if _local(c) == "num"), "")
            head = next((_text(c) for c in child if _local(c) == "heading"), "")
            sec.passages.append(Passage(child.get("identifier"), ident, num, head, "subsection"))
        elif name == "sourceCredit":
            sec.credit_refs = [r.get("href") for r in child.iter() if _local(r) == "ref" and r.get("href")]
            sec.original, sec.enacted_by = _enactor(child)
    for note in root.iter():
        if _local(note) != "note":
            continue
        head_el = next((c for c in note if _local(c) == "heading"), None)
        heading = _text(head_el) if head_el is not None else ""
        topic = note.get("topic") or ""
        if topic == "amendments":
            for p in note:
                if _local(p) == "p":
                    sec.amendments.append(_amendment(p))
            continue
        quoted = {}
        for q in note.iter():
            if _local(q) == "quotedContent" and q.get("origin"):
                quoted[q.get("origin")] = _text(q)
        body = squash(" ".join(_text(c) for c in note if _local(c) != "heading"))
        sec.notes.append(Note(id=note.get("id") or "", topic=topic, heading=heading, text=body,
                              origins=list(quoted), quoted=quoted,
                              refs=[r.get("href") for r in note.iter() if _local(r) == "ref" and r.get("href")]))
    return sec


def _enactor(credit) -> tuple[str | None, str | None]:
    """(first provision cited, the provision that enacted the section). `Pub. L. 92–318, title IX,
    § 908, as added Pub. L. 100–259, § 3(a), …` → the second is Pub. L. 100-259 § 3(a)."""
    refs = [(r.get("href"), r) for r in credit.iter() if _local(r) == "ref" and (r.get("href") or "").startswith("/us/")]
    refs = [(h, r) for h, r in refs if not h.startswith("/us/stat/")]
    if not refs:
        return None, None
    first = refs[0][0]
    text = "".join(credit.itertext())
    m = re.search(r"as added (?:by )?Pub\. L\. (\d+)[–-](\d+)", text)
    if m:
        law = f"/us/pl/{m[1]}/{m[2]}"
        for h, _ in refs:
            if h.startswith(law + "/") or h == law:
                return first, h
    return first, first


def _amendment(p) -> Amendment:
    text = _text(p)
    m = re.match(r"(?:(\d{4})—)?\s*(.*)", text)
    year, rest = m[1], m[2]
    subsecs: list[str] = []
    lead = re.match(r"Subsecs?\. ((?:\([a-z]+\)(?:\(\w+\))*(?:,| and| to)? ?)+)\.", rest)
    if lead:
        letters = re.findall(r"(?:^|[ ,])\(([a-z]+)\)", lead[1])
        rng = re.search(r"\(([a-z])\)[^,]*? to \(([a-z])\)", lead[1])
        if rng:
            letters += [chr(c) for c in range(ord(rng[1]), ord(rng[2]) + 1)]
        subsecs = sorted(set(letters), key=letters.index)
    refs = [r.get("href") for r in p.iter() if _local(r) == "ref" and (r.get("href") or "").startswith("/us/pl/")]
    adds = bool(re.search(r"\badded subsecs?\.", rest))
    return Amendment(year, subsecs, refs, text, adds)
