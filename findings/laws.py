"""Laws from the Statutes at Large site: tables of contents, and statements found in them."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import config
from .api import Client
from .text import (ancestors, formulas, slice_subsection, law_of, names, olrc_href, scope_words, section_id,
                   segments, squash, subsection_before, unit_kind, within)


@dataclass
class Law:
    identifier: str
    label: str
    short_titles: list[str]
    long_title: str
    enacted: str
    citation: str
    toc: list[dict]
    by_num: dict = field(default_factory=dict)   # (division, num) → section identifier

    @property
    def sections(self) -> list[dict]:
        return [t for t in self.toc if t.get("is_section")]

    def resolve(self, href: str) -> str | None:
        """An OLRC-style href (`/us/pl/102/166/s105/a`) → the site's identifier of that provision
        (`/us/pl/102/166/tI/s105/a`)."""
        law = law_of(href)
        if law != self.identifier:
            return None
        segs = segments(href)
        div = next((s[1:] for s in segs if unit_kind(s) == "division"), None)
        sec = next((s for s in segs if unit_kind(s) == "section"), None)
        if not sec:
            return self.identifier
        base = self.by_num.get((div, sec[1:]))
        if not base:
            return None
        below = segs[segs.index(sec) + 1:]
        return base + "".join("/" + b for b in below)


def load_law(client: Client, identifier: str) -> Law | None:
    m = re.match(r"/us/pl/(\d+)/(\d+)$", identifier)
    if not m:
        return None
    j = client.json("stat", f"/api/v1/laws/{m[1]}/{m[2]}")
    if not j:
        return None
    L = j["law"]
    law = Law(identifier=identifier, label=L["label"], short_titles=L.get("short_titles") or [],
              long_title=squash(L.get("official_title") or ""), enacted=L.get("enacted") or "",
              citation=L.get("citation") or "", toc=j.get("toc") or [])
    for t in law.sections:
        segs = segments(t["identifier"])
        div = next((s[1:] for s in segs if unit_kind(s) == "division"), None)
        law.by_num.setdefault((div, (t["num"] or "").lstrip(". ")), t["identifier"])
    return law


@dataclass
class Statement:
    identifier: str
    law: str
    heading: str
    kinds: list[str]
    detected_by: list[str]
    text: str
    scope: str
    scope_level: str
    scope_basis: str
    names: dict
    pages: list[dict]
    currency: dict | None
    compiled: str | None
    formula: str | None

    @property
    def kind(self) -> str:
        return self.kinds[0]

    @property
    def olrc(self) -> str:
        return olrc_href(self.identifier)


def heading_candidate(heading: str) -> bool:
    return bool(heading and config.HEADING.search(heading) and not config.NOT_STATEMENT_HEADING.search(heading))


def candidates(law: Law, touching: list[str]) -> dict[str, str]:
    """{section identifier: why it is read}. `touching` are the law's provisions that enacted or
    amended a passage, or that a note under a passage cites."""
    out: dict[str, str] = {}
    secs = law.sections
    if len(secs) <= config.READ_WHOLE_LAW_MAX:
        for t in secs:
            out[t["identifier"]] = "whole law read"
    for t in secs:
        if heading_candidate(t.get("heading") or ""):
            out.setdefault(t["identifier"], "heading")
        if len(ancestors(t["identifier"])) == 1:
            out.setdefault(t["identifier"], "top-level section")
    units = set()
    for p in touching:
        for a in ancestors(p):
            units.add(a)
    for t in secs:
        parent = ancestors(t["identifier"])[-1]
        if parent in units:
            out.setdefault(t["identifier"], "in a unit that holds a provision touching a passage")
    return out


def _scope(identifier: str, text: str, kinds: list[str], siblings: list[str],
           section_heading_is_statement: bool) -> tuple[str, str, str]:
    """(scope identifier, level, basis).

    The unit the text names ("this Act", "this title"). Without such words: a statement that is a
    subsection of an operative section speaks for that section; a section among the first three of
    its unit speaks for the unit (findings and purposes open the unit they serve); any other
    section speaks for itself."""
    words = scope_words(text)
    sec = section_id(identifier)
    below_section = sec != identifier
    anc = ancestors(identifier)
    law = anc[0]
    for w in words:
        level = config.SCOPE_WORDS[w]
        if level == "law":
            # "this Act" inside a division is often the division's own Act: say so, keep the law.
            return law, "law", 'the text says "this Act"'
        if level == "section":
            return sec, "section", 'the text says "this section"'
        for a in reversed(anc[1:]):
            if unit_kind(segments(a)[-1]) == level:
                return a, level, f'the text says "this {w}"'
    if below_section and not section_heading_is_statement and "legislative-history" not in kinds:
        return sec, "section", "a subsection of an operative section; it speaks for that section"
    pos = siblings.index(sec) if sec in siblings else 99
    if pos >= 3:
        return sec, "section", "no self-reference in the text, and not among the first sections of its unit"
    if len(anc) == 1 or (below_section and len(anc) == 2):
        return law, "law", "an opening section of the Act, no self-reference in the text"
    parent = ancestors(sec)[-1]
    return parent, unit_kind(segments(parent)[-1]) or "unit", "an opening section of its unit, no self-reference in the text"


def read_statements(client: Client, law: Law, ids: dict[str, str]) -> tuple[list[Statement], list[dict]]:
    """Statements in the candidate sections, and a record of every candidate read."""
    statements, read = [], []
    heads = {t["identifier"]: t.get("heading") or "" for t in law.toc}
    for ident, why in ids.items():
        j = client.json("stat", "/api/v1" + ident)
        if not j:
            read.append({"identifier": ident, "why": why, "result": "not served"})
            continue
        text = squash(j.get("text") or "")
        heading = squash(j.get("heading") or heads.get(ident, ""))
        hits = formulas(text)
        by_heading = heading_candidate(heading)
        construction = bool(config.CONSTRUCTION_HEADING.search(heading)) and not hits
        if not hits and not by_heading and not construction:
            read.append({"identifier": ident, "why": why, "result": "no formula"})
            continue
        if by_heading and not hits:
            read.append({"identifier": ident, "why": why, "result": "heading only, no formula in text",
                         "heading": heading})
            continue
        target, stext, sub = ident, text, None
        if hits:
            first = hits[0]
            sub = subsection_before(text, first[1])
            if sub and not by_heading and re.search(rf"\({sub}\)", text[:first[1]]):
                sj = client.json("stat", "/api/v1" + ident + "/" + sub)
                if sj and sj.get("text"):
                    target, stext = ident + "/" + sub, squash(sj["text"])
                    if stext[:40] == text[:40]:
                        # the site answered the subsection with the whole section's text
                        stext = slice_subsection(text, sub, first[1])
                else:
                    # the site does not serve the subsection: cut it out of the section's text
                    target, stext = ident + "/" + sub, slice_subsection(text, sub, first[1])
        kinds = []
        for k, _, _ in hits:
            if k not in kinds:
                kinds.append(k)
        if construction:
            kinds = ["construction"]
        if not kinds:
            continue
        sec = section_id(target)
        parent = ancestors(sec)[-1]
        siblings = [t["identifier"] for t in law.sections if ancestors(t["identifier"])[-1] == parent]
        scope, level, basis = _scope(target, stext, kinds, siblings, by_heading)
        alt = next((a for a in j.get("alternatives") or [] if a.get("view") == "compiled"), None)
        statements.append(Statement(
            identifier=target, law=law.identifier, heading=heading, kinds=kinds,
            detected_by=(["heading"] if by_heading else []) + (["text"] if hits else []) + (["construction heading"] if construction else []),
            text=stext, scope=scope, scope_level=level, scope_basis=basis, names=names(stext),
            pages=j.get("pages") or [], currency=j.get("currency"),
            compiled=(alt or {}).get("url"), formula=hits[0][2] if hits else None))
        read.append({"identifier": ident, "why": why, "result": "statement", "statement": target, "kinds": kinds})
    return statements, read


def long_title_statement(law: Law) -> Statement:
    return Statement(identifier=law.identifier, law=law.identifier, heading="Long title", kinds=["long-title"],
                     detected_by=["law record"], text=law.long_title, scope=law.identifier, scope_level="law",
                     scope_basis="the long title precedes the enacting clause and describes the whole Act",
                     names=names(law.long_title), pages=[], currency=None, compiled=None, formula=None)
