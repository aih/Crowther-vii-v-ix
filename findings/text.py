"""Text helpers: identifiers, quotation masking, statement formulas, scope words."""
from __future__ import annotations

import difflib
import re

from . import config

LAW_RX = re.compile(r"^(/us/pl/\d+/\d+)(/.*)?$")


def squash(s: str) -> str:
    return " ".join((s or "").replace("­", "").split())


def law_of(identifier: str) -> str | None:
    m = LAW_RX.match(identifier or "")
    return m[1] if m else None


def segments(identifier: str) -> list[str]:
    m = LAW_RX.match(identifier or "")
    return [p for p in (m[2] or "").split("/") if p] if m else []


def unit_kind(seg: str) -> str | None:
    """`tII` → 'title', `dW` → 'division', `s105` → 'section', `a` → None (below a section)."""
    if re.fullmatch(r"s\.?\d+[A-Za-z0-9]*(?:[-–]\d+)?", seg):
        return "section"
    for prefix, kind in config.UNIT_PREFIXES:
        if re.fullmatch(prefix + r"[A-Z0-9]+", seg):
            return kind
    return None


def section_id(identifier: str) -> str | None:
    """The identifier cut at its section: `/us/pl/102/166/tI/s105/b` → `/us/pl/102/166/tI/s105`."""
    law = law_of(identifier)
    if not law:
        return None
    out = law
    for seg in segments(identifier):
        out += "/" + seg
        if unit_kind(seg) == "section":
            return out
    return None


def olrc_href(identifier: str) -> str:
    """OLRC's form of a law citation keeps the division and drops the other units above a
    section: `/us/pl/102/166/tI/s105/b` → `/us/pl/102/166/s105/b`."""
    law = law_of(identifier)
    if not law:
        return identifier
    out, seen_section = law, False
    for seg in segments(identifier):
        kind = unit_kind(seg)
        if seen_section or kind in ("division", "section"):
            # the Statutes at Large site serves one section of Pub. L. 88-352 as `s.706`
            out += "/" + (re.sub(r"^s\.", "s", seg) if kind == "section" else seg)
        if kind == "section":
            seen_section = True
    return out


def ancestors(identifier: str) -> list[str]:
    """Units containing the identifier, outermost first, the law included."""
    law = law_of(identifier)
    if not law:
        return []
    out, cur = [law], law
    for seg in segments(identifier)[:-1]:
        cur += "/" + seg
        out.append(cur)
    return out


def within(inner: str, outer: str) -> bool:
    return inner == outer or inner.startswith(outer + "/")


def mask_quotes(text: str) -> str:
    """Text with everything inside curly double quotes blanked, positions kept. Amending
    sections quote the text they insert; a formula inside the quotation belongs to the host Act."""
    # Not nested: in amendatory text every quoted paragraph opens with “ and only the last
    # closes, so an opening mark inside a quotation does not deepen it.
    out, inside = [], False
    for ch in text:
        if ch == "“":
            inside = True
            out.append(" ")
        elif ch == "”":
            inside = False
            out.append(" ")
        else:
            out.append(" " if inside else ch)
    return "".join(out)


def formulas(text: str) -> list[tuple[str, int, str]]:
    """(kind, position, matched words) for every statement formula outside quotations."""
    masked = mask_quotes(text)
    hits = []
    for kind, rx in config.FORMULAS:
        for m in rx.finditer(masked):
            hits.append((kind, m.start(), m.group(0)))
    return sorted(hits, key=lambda h: h[1])


def scope_words(text: str) -> list[str]:
    """`this Act`, `this title`, … outside quotations, in order of appearance, deduplicated."""
    masked = mask_quotes(text)
    out = []
    for m in re.finditer(r"\bthis (Act|title|part|subtitle|division|chapter|subchapter|subpart|section)\b",
                         masked, re.I):
        w = m[1].lower()
        if re.search(r"(?:enactment|effective date) of $", masked[max(0, m.start() - 25):m.start()]):
            continue
        if re.match(r"\s+may be cited\b", masked[m.end():m.end() + 20]):
            continue
        if w not in out:
            out.append(w)
    return out


def names(text: str) -> dict[str, str]:
    """{'IX'|'VI'|'VII'|'act': the phrase that names it} for each target the text names."""
    out = {}
    for key, t in config.TITLES.items():
        for rx in t["names"]:
            m = re.search(rx, text, re.I)
            if m:
                out[key] = m.group(0)
                break
    if "VI" not in out and "VII" not in out:
        for m in re.finditer(config.NAMES_ACT, text):
            if not re.search(r"title [IVXLC]+ of (?:the )?$", text[max(0, m.start() - 20):m.start()], re.I):
                out["act"] = m.group(0)
                break
    return out


def subsection_before(text: str, pos: int) -> str | None:
    """The designation of the subsection a formula sits in: the last `(x)` that opens a
    subsection (a lower-case letter after a sentence end or the section heading) before `pos`.
    A `(x)` inside a sentence ("subsection (a) of section 716") is a cross-reference."""
    masked = mask_quotes(text)[:pos]
    found = None
    for m in re.finditer(r"(?:^|[.:—]\s)\(([a-z])\)\s", masked):
        found = m[1]
    return found


def similarity(a: str, b: str) -> float:
    def norm(s: str) -> str:
        s = re.sub(r"\[[^\[\]]*\]", " ", s)
        s = re.sub(r"^\s*(?:SEC(?:TION)?\.?\s*\d+[A-Za-z]*\.\s*)", " ", s, flags=re.I)
        s = re.sub(r"[“”‘’\"']", "", s)
        return squash(s).lower()
    a, b = norm(a), norm(b)
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def slice_subsection(text: str, sub: str, pos: int) -> str:
    """The text of subsection `sub` out of a whole section's text, from its `(sub)` marker before
    `pos` to the next subsection marker after it."""
    masked = mask_quotes(text)
    start = None
    for m in re.finditer(rf"(?:^|[.:—]\s)\(({re.escape(sub)})\)\s", masked[:pos]):
        start = m.start(1) - 1
    if start is None:
        return text
    nxt = chr(ord(sub) + 1) if len(sub) == 1 else None
    end = len(text)
    if nxt:
        m = re.search(rf"(?:[.:;]\s)\({nxt}\)\s", masked[pos:])
        if m:
            end = pos + m.start() + 1
    return text[start:end].strip()
