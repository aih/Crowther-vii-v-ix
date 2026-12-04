"""Collect passages, laws, statements, lodging and coverage into `data/pipeline.json`."""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

from . import config
from .api import ROOT, SITES, Client
from .code import CodeSection, parse_section
from .laws import Law, Statement, candidates, heading_candidate, load_law, long_title_statement, read_statements
from .text import formulas, law_of, names, olrc_href, section_id, similarity, squash, within

OUT = ROOT / "data" / "pipeline.json"


def usc_citation(identifier: str) -> str:
    m = re.match(r"/us/usc/t(\w+)/s([^/]+)((?:/[^/]+)*)$", identifier)
    if not m:
        return identifier
    tail = "".join(f"({p})" for p in m[3].split("/") if p)
    return f"{m[1]} U.S.C. § {m[2]}{tail}"


def law_citation(identifier: str, law: Law | None = None) -> str:
    m = re.match(r"/us/pl/(\d+)/(\d+)((?:/[^/]+)*)$", identifier)
    if not m:
        return identifier
    out = f"Pub. L. {m[1]}-{m[2]}"
    parts = [p for p in m[3].split("/") if p]
    sub = []
    for p in parts:
        if p.startswith("d") and p[1:].isupper():
            out += f", div. {p[1:]}"
        elif re.fullmatch(r"t[IVXLC]+|t\d+", p):
            out += f", title {p[1:]}"
        elif re.fullmatch(r"s\d+\w*", p):
            out += f", § {p[1:]}"
        elif re.fullmatch(r"(st|pt|spt|ch|sch)[A-Z0-9]+", p):
            continue
        else:
            sub.append(p)
    return out + "".join(f"({s})" for s in sub)


class Pipeline:
    def __init__(self, client: Client):
        self.c = client
        self.code: dict[str, CodeSection] = {}
        self.laws: dict[str, Law] = {}
        self.log: list[str] = []

    # -- the Code ------------------------------------------------------------------------
    def code_section(self, identifier: str) -> CodeSection | None:
        if identifier in self.code:
            return self.code[identifier]
        j = self.c.json("usc", "/api/v1" + identifier, {"format": "json"})
        if not j or not j.get("xml"):
            self.log.append(f"Code section not served: {identifier}")
            return None
        self.code[identifier] = parse_section(j)
        return self.code[identifier]

    def unit_sections(self, unit: str) -> list[str]:
        j = self.c.json("usc", "/api/v1" + unit, {"format": "json"})
        return [s["identifier"] for s in (j or {}).get("sections", [])]

    def law(self, identifier: str) -> Law | None:
        if identifier not in self.laws:
            law = load_law(self.c, identifier)
            if not law:
                self.log.append(f"law not served: {identifier}")
                return None
            self.laws[identifier] = law
        return self.laws[identifier]

    def cited_by(self, identifier: str) -> list[dict]:
        out, offset = [], 0
        while True:
            j = self.c.json("stat", "/api/v1/cited-by", {"identifier": identifier, "limit": 100, "offset": offset})
            if not j:
                return out
            out += j.get("sections") or []
            offset += 100
            if offset >= (j.get("total") or 0):
                return out

    # -- the run -------------------------------------------------------------------------
    def run(self) -> dict:
        # 1. Passages
        sections: dict[str, str] = {}            # Code section → title key
        for key, t in config.TITLES.items():
            for unit in t["code"]:
                for s in self.unit_sections(unit):
                    sections[s] = key
        for s, key in config.RELATED.items():
            sections[s] = key
        for s in sections:
            self.code_section(s)

        # 2. Each title as enacted, mapped to the Code
        titles = {}
        for key, t in config.TITLES.items():
            law = self.law(t["law"])
            act_sections = []
            for sec in law.sections if law else []:
                if not within(sec["identifier"], t["act"]):
                    continue
                own = olrc_href(sec["identifier"])
                if own == t["law"]:
                    self.log.append(f"no section number in identifier {sec['identifier']}")
                    continue
                if (sec["num"] or "").startswith("."):
                    self.log.append(f"Statutes at Large site: section identifier {sec['identifier']} has a stray period")
                code = sorted({c["identifier"] for c in self.cited_by(own)
                               if any(_is_credit(r) and within(olrc_href(r.get("href", "")), own)
                                      for r in c.get("refs", []))})
                act_sections.append({"identifier": sec["identifier"], "num": sec["num"],
                                     "heading": sec.get("heading"), "code": code})
            in_units = {s for s, k in sections.items() if k == key}
            elsewhere = sorted({c for a in act_sections for c in a["code"]} - in_units)
            titles[key] = {**{k: v for k, v in t.items() if k != "names"}, "act_sections": act_sections,
                           "elsewhere": elsewhere}

        # 3. The laws that touch the passages
        touching: dict[str, set[str]] = {}

        def touch(href: str | None):
            law = law_of(href or "")
            if law:
                touching.setdefault(law, set()).add(href)

        for s in sections:
            cs = self.code.get(s)
            if not cs:
                continue
            for h in cs.credit_refs:
                touch(h)
            for a in cs.amendments:
                for h in a.refs:
                    touch(h)
            for n in cs.notes:
                for h in n.origins:
                    touch(h)
                if n.refs and n.topic not in ("amendments", "referencesInText", "codification"):
                    touch(n.refs[0])

        # 4. Statements in those laws
        statements: list[Statement] = []
        reads: dict[str, list[dict]] = {}
        resolved_touching: dict[str, list[str]] = {}
        for lid in sorted(touching, key=_law_sort):
            law = self.law(lid)
            if not law:
                continue
            res = sorted({r for r in (law.resolve(h) for h in touching[lid]) if r})
            resolved_touching[lid] = res
            sts, read = read_statements(self.c, law, candidates(law, res))
            statements += sts
            reads[lid] = read
            if law.long_title:
                statements.append(long_title_statement(law))

        # 5. Corpus sweep: statements naming the titles in laws that never touched them
        sweep = self.sweep(statements, reads)
        statements += sweep["statements"]

        # 6. Lodging
        lodging = {st.identifier: self.lodging(st) for st in statements if st.kind != "long-title"}

        # 7. Coverage
        links = self.coverage(sections, statements)

        return {
            "generated": dt.date.today().isoformat(),
            "sources": dict(SITES),
            "usc_status": self._usc_status(),
            "titles": titles,
            "sections": [self.section_record(s, sections[s], titles) for s in sections if s in self.code],
            "laws": {lid: self.law_record(lid, resolved_touching.get(lid, []), reads.get(lid, []))
                     for lid in sorted(self.laws, key=_law_sort)},
            "statements": [self.statement_record(st, lodging.get(st.identifier, [])) for st in statements],
            "links": links,
            "sweep": {k: v for k, v in sweep.items() if k != "statements"},
            "log": self.log,
        }

    def _usc_status(self) -> dict:
        j = self.c.json("usc", "/api/v1/status") or {}
        keep = {}
        for k, v in j.items():
            if isinstance(v, (str, int, float)) or k in ("latest", "newest", "release", "current"):
                keep[k] = v
        return keep

    # -- sweep ---------------------------------------------------------------------------
    def sweep(self, statements: list[Statement], reads: dict) -> dict:
        seen = {st.identifier for st in statements} | {r["identifier"] for rs in reads.values() for r in rs}
        found: list[Statement] = []
        results = []
        for q in config.SWEEP_QUERIES:
            status, body = self.c.get("stat", "/api/v1/search", {"q": q, "limit": config.SWEEP_LIMIT})
            if status != 200 or not isinstance(body, dict):
                results.append({"query": q, "status": status, "hits": 0})
                continue
            hits = body.get("results") or []
            results.append({"query": q, "status": status, "hits": len(hits), "total": body.get("total")})
            for h in hits:
                ident = h.get("identifier") or ""
                if h.get("level") != "section" or ident in seen or not law_of(ident):
                    continue
                snippet = squash(re.sub(r"<[^>]+>", "", " ".join(h.get("snippets") or [])))
                if not (heading_candidate(h.get("heading") or "") or formulas(snippet)):
                    continue
                seen.add(ident)
                law = self.law(law_of(ident))
                if not law:
                    continue
                sts, _ = read_statements(self.c, law, {ident: f"search: {q}"})
                for st in sts:
                    if any(k in st.names for k in config.TITLES):
                        st.detected_by.append("corpus search")
                        found.append(st)
        return {"queries": results, "statements": found,
                "found": [st.identifier for st in found]}

    # -- lodging -------------------------------------------------------------------------
    def lodging(self, st: Statement) -> list[dict]:
        out = []
        href = st.olrc
        sec = olrc_href(section_id(st.identifier) or st.identifier)

        def related(r: dict) -> bool:
            h = olrc_href(r.get("href", ""))
            # a citation of the statement or of something inside it; for a statement that is a
            # subsection, a credit citing its whole section (the section was codified with it)
            return within(h, href) or (_is_credit(r) and h == sec and sec != href)

        cites = [(c, [r for r in c.get("refs", []) if related(r)], "statement") for c in self.cited_by(sec)]
        tm = re.match(r"(/us/pl/\d+/\d+)(?:/d[A-Z]+)?.*?/(t[IVXLC]+)/", st.identifier)
        if not any(rs for _, rs, _ in cites) and tm:
            # nothing cites the statement: a note may describe the whole title it sits in
            title = f"{tm[1]}/{tm[2]}"
            cites = [(c, [r for r in c.get("refs", []) if r.get("href") == title and not _is_credit(r)], "enclosing title")
                     for c in self.cited_by(title)]
        for c, refs, basis in cites:
            if not refs:
                continue
            usc = c["identifier"]
            if any(_is_credit(r) for r in refs):
                out.append({"kind": "codified", "code": usc, "citation": usc_citation(usc), "basis": basis, "note": None})
            if any(not _is_credit(r) and r.get("context") != "text" for r in refs):
                cs = self.code_section(usc)
                title_href = refs[0]["href"] if basis == "enclosing title" else None
                for n in (cs.notes if cs else []):
                    origin = next((o for o in n.origins if within(href, olrc_href(o)) or within(olrc_href(o), href)), None)
                    if origin and basis == "statement":
                        sim = similarity(n.quoted[origin], st.text)
                        out.append({"kind": "set-out", "code": usc, "citation": usc_citation(usc),
                                    "note": {"id": n.id, "heading": n.heading}, "basis": basis,
                                    "origin": origin, "similarity": round(sim, 3)})
                        continue
                    about = [r for r in n.refs if (title_href and r == title_href) or (not title_href and within(olrc_href(r), href))]
                    if about:
                        first = n.refs[0]
                        lead = first == title_href if title_href else within(olrc_href(first), href)
                        out.append({"kind": "described" if lead else "referenced", "code": usc,
                                    "citation": usc_citation(usc), "note": {"id": n.id, "heading": n.heading},
                                    "basis": basis, "excerpt": n.text[:400]})
            if any(r.get("context") == "text" for r in refs):
                out.append({"kind": "cited-in-text", "code": usc, "citation": usc_citation(usc), "basis": basis, "note": None})
        return out

    # -- coverage ------------------------------------------------------------------------
    def coverage(self, sections: dict[str, str], statements: list[Statement]) -> list[dict]:
        links = []
        for s, key in sections.items():
            cs = self.code.get(s)
            if not cs:
                continue
            for p in cs.passages:
                letter = p.identifier.rsplit("/", 1)[-1] if p.level == "subsection" else None
                enactor, enactor_evidence = cs.enacted_by, f"source credit: {cs.credit_text}"
                amenders: list[tuple[str, str, str]] = []     # (href, evidence, level)
                for a in cs.amendments:
                    if letter and letter in a.subsecs:
                        if a.adds and a.refs:
                            enactor, enactor_evidence = a.refs[0], f"amendment note: {a.text}"
                        else:
                            amenders += [(h, f"amendment note: {a.text}", "subsection") for h in a.refs]
                    elif not letter and not a.subsecs:
                        amenders += [(h, f"amendment note: {a.text}", "section") for h in a.refs]
                if not letter:
                    noted = {law_of(h) for h, _, _ in amenders} | {law_of(h) for a in cs.amendments for h in a.refs}
                    for h in cs.credit_refs:
                        if law_of(h) and h != cs.enacted_by and law_of(h) not in noted:
                            amenders.append((h, f"source credit: {cs.credit_text}", "section, subsection not identified"))
                note_refs = [r for n in cs.notes for r in n.origins + n.refs]
                for st in statements:
                    law = self.laws.get(st.law)
                    if not law:
                        continue
                    st_sec = olrc_href(section_id(st.identifier) or st.identifier)
                    findable = st.kind != "long-title" and any(
                        within(olrc_href(r), st.olrc) or olrc_href(r) == st_sec for r in note_refs)
                    base = {"statement": st.identifier, "passage": p.identifier, "section": s, "title": key,
                            "findable_here": findable}
                    if st.kind == "long-title":
                        if enactor and law_of(enactor) == st.law:
                            links.append({**base, "relation": "long-title", "level": p.level,
                                          "evidence": "the Act that enacted this passage: " + enactor_evidence})
                        elif any(law_of(h) == st.law for h, _, _ in amenders) and key in st.names:
                            links.append({**base, "relation": "long-title", "level": p.level,
                                          "evidence": f"the long title of an amending Act names {config.TITLES[key]['label']}"})
                        continue
                    if enactor and law_of(enactor) == st.law:
                        r = law.resolve(enactor)
                        # a statement inside one subsection of the enacting section covers the
                        # passage with that designation
                        sub_scope = (r and letter and st.scope.startswith(r + "/")
                                     and st.scope[len(r) + 1:] == letter)
                        if r and (within(r, st.scope) or sub_scope):
                            links.append({**base, "relation": "enacted-with", "level": p.level,
                                          "provision": r, "evidence": enactor_evidence})
                    for h, ev, lvl in amenders:
                        if law_of(h) != st.law:
                            continue
                        r = law.resolve(h)
                        if r and within(r, st.scope):
                            links.append({**base, "relation": "amending-act", "level": lvl,
                                          "provision": r, "evidence": ev})
                    if p.level == "section" and key in st.names:
                        links.append({**base, "relation": "names-title", "level": "title",
                                      "evidence": f'the text names it: "{st.names[key]}"'})
                    if p.level == "section" and "act" in st.names and key in ("VI", "VII"):
                        links.append({**base, "relation": "names-act", "level": "act",
                                      "evidence": f'the text names the Act, not a title: "{st.names["act"]}"'})
        # one link per (statement, passage, relation)
        seen, out = set(), []
        for l in links:
            k = (l["statement"], l["passage"], l["relation"])
            if k not in seen:
                seen.add(k)
                out.append(l)
        return out

    # -- records -------------------------------------------------------------------------
    def section_record(self, s: str, key: str, titles: dict) -> dict:
        cs = self.code[s]
        title = config.TITLES[key]
        part = None
        if cs.original:
            law = self.laws.get(law_of(cs.original) or "")
            r = law.resolve(cs.original) if law else None
            first = cs.credit_text.strip("( ").split(";")[0]
            m = re.match(r"Pub\. L\. (\d+)[–-](\d+), title ([IVX]+)\b", first)
            by_credit = bool(m and f"/us/pl/{m[1]}/{m[2]}" == title["law"] and f"/t{m[3]}" == title["act"][len(title["law"]):])
            part = bool(r and within(r, title["act"])) or by_credit
        return {
            "identifier": s, "citation": usc_citation(s), "num": cs.num, "heading": cs.heading,
            "status": cs.status, "title": key, "related": s in config.RELATED,
            "part_of_title": part, "credit": cs.credit_text, "original": cs.original,
            "enacted_by": cs.enacted_by,
            "enacted_by_citation": law_citation(cs.enacted_by) if cs.enacted_by else None,
            "passages": [{"identifier": p.identifier, "citation": usc_citation(p.identifier), "num": p.num,
                          "heading": p.heading, "level": p.level,
                          "added_by": next((a.text for a in cs.amendments if a.adds and p.level == "subsection"
                                            and p.identifier.rsplit("/", 1)[-1] in a.subsecs), None)}
                         for p in cs.passages],
            "notes": [{"id": n.id, "topic": n.topic, "heading": n.heading} for n in cs.notes
                      if n.heading and n.topic not in ("editorialNotes", "statutoryNotes", "execDoc")],
        }

    def law_record(self, lid: str, touching: list[str], read: list[dict]) -> dict:
        law = self.laws[lid]
        return {"identifier": lid, "label": law.label, "citation": law.citation, "enacted": law.enacted,
                "short_titles": law.short_titles, "long_title": law.long_title,
                "sections": len(law.sections), "touching": touching, "read": read}

    def statement_record(self, st: Statement, lodging: list[dict]) -> dict:
        law = self.laws.get(st.law)
        return {
            "identifier": st.identifier, "olrc": st.olrc, "law": st.law,
            "citation": law_citation(st.identifier) if st.kind != "long-title" else (law.label if law else st.law),
            "stat": ", ".join(p["page"].replace("/us/stat/", "").replace("/", " Stat. ") for p in st.pages[:1]) or (law.citation if law else ""),
            "pdf": st.pages[0]["pdf"] if st.pages else None,
            "enacted": law.enacted if law else None,
            "short_titles": law.short_titles if law else [],
            "heading": st.heading, "kind": st.kind, "kinds": st.kinds, "detected_by": st.detected_by,
            "formula": st.formula, "text": st.text, "scope": st.scope, "scope_level": st.scope_level,
            "scope_basis": st.scope_basis, "names": st.names, "currency": st.currency,
            "compiled": st.compiled, "lodging": lodging,
        }


def _is_credit(ref: dict) -> bool:
    return (ref.get("context") or "").replace("_", "").lower() == "sourcecredit"


def _law_sort(lid: str):
    m = re.match(r"/us/pl/(\d+)/(\d+)", lid)
    return (int(m[1]), int(m[2])) if m else (0, 0)


def run(client: Client | None = None) -> dict:
    data = Pipeline(client or Client()).run()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    return data
