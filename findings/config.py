"""What the pipeline looks at and the patterns it looks for."""
from __future__ import annotations

import re

RELEASE_NOTE = "US Code text and notes are the US Code site's newest release point at fetch time."

# The three titles. `act` is the title as enacted; `code` the Code units OLRC classified it to.
TITLES = {
    "IX": {
        "label": "Title IX",
        "name": "Title IX of the Education Amendments of 1972",
        "act": "/us/pl/92/318/tIX",
        "law": "/us/pl/92/318",
        "code": ["/us/usc/t20/ch38"],
        "names": [r"title IX of the Education Amendments of 1972", r"\b20 U\.\s?S\.\s?C\. 1681\b",
                  r"Patsy T\. Mink Equal Opportunity in Education Act"],
    },
    "VI": {
        "label": "Title VI",
        "name": "Title VI of the Civil Rights Act of 1964",
        "act": "/us/pl/88/352/tVI",
        "law": "/us/pl/88/352",
        "code": ["/us/usc/t42/ch21/schV"],
        "names": [r"title VI of the Civil Rights Act of 1964", r"\b42 U\.\s?S\.\s?C\. 2000d\b(?![–-])"],
    },
    "VII": {
        "label": "Title VII",
        "name": "Title VII of the Civil Rights Act of 1964",
        "act": "/us/pl/88/352/tVII",
        "law": "/us/pl/88/352",
        "code": ["/us/usc/t42/ch21/schVI"],
        "names": [r"title VII of the Civil Rights Act of 1964", r"\b42 U\.\s?S\.\s?C\. 2000e\b(?![–-])"],
    },
}

# Code sections outside the three units that the question turns on: § 1981a is Title VII's
# damages remedy (Pub. L. 102-166 § 102), placed in 42 U.S.C. ch. 21 subch. I.
RELATED = {"/us/usc/t42/s1981a": "VII"}

# A bare mention of the Act names Titles VI and VII alike; recorded, labelled, never per-title.
NAMES_ACT = r"\bCivil Rights Act of 1964\b"

HEADING = re.compile(r"find|purpose|polic|sense of|declar|statement of|intent", re.I)
NOT_STATEMENT_HEADING = re.compile(
    r"for purposes of|purposes of (determining|section|the)|policyholder|policies$|insurance polic|"
    r"police|statement of appropriations|explanatory statement|statements? and misrepresent|"
    r"findings and award|affidavit", re.I)

# Opening formulas of a statement, by kind.
FORMULAS: list[tuple[str, re.Pattern]] = [
    ("findings", re.compile(r"\b(?:The )?Congress (?:hereby )?(?:finds|found|makes the following findings)\b"
                            r"|\bCongress (?:hereby )?finds and declares\b", re.I)),
    ("purposes", re.compile(r"\b(?:The|Its) (?:purposes?|objectives?) of (?:this|the) "
                            r"(?:Act|title|part|subtitle|division|chapter|subchapter|section|amendments?)"
                            r"(?: [^.;]{0,80})? (?:is|are|shall be)\b"
                            r"|\bIt is (?:the|a) purpose of\b", re.I)),
    ("policy", re.compile(r"\bIt is (?:hereby )?(?:declared to be )?the policy of\b"
                          r"|\bit shall (?:be|lie) the policy of the United States\b"
                          r"|\bCongress (?:hereby )?declares\b", re.I)),
    ("sense-senate", re.compile(r"\bthe sense of the Senate\b", re.I)),
    ("sense", re.compile(r"\bthe sense of (?:the )?(?:Congress|Senate|House of Representatives)\b", re.I)),
    ("intent", re.compile(r"\bIt is the intent of (?:the )?Congress\b|\bCongress intends\b", re.I)),
    ("legislative-history", re.compile(r"\b(?:considered|relied upon[^.]{0,40}as) legislative history\b", re.I)),
    ("whereas", re.compile(r"^\W*Whereas\b")),
]

CONSTRUCTION_HEADING = re.compile(r"construction|construed|interpretation", re.I)

KIND_LABELS = {
    "findings": "Findings",
    "purposes": "Purposes",
    "policy": "Statement of policy",
    "sense": "Sense of Congress",
    "sense-senate": "Sense of the Senate",
    "intent": "Statement of intent",
    "legislative-history": "Legislative history directive",
    "whereas": "Preamble (whereas clauses)",
    "construction": "Rule of construction",
    "long-title": "Long title",
}

# A law with more sections than this has only its heading candidates and the titles that touch
# the passages read in full.
READ_WHOLE_LAW_MAX = 70

# Keyword queries for the corpus sweep on the Statutes at Large site's search.
# Three terms at most: on 2026-12-03 the site's search answered 503 ("search is unavailable") to
# every query of four or more terms tried, and 200 to shorter ones.
SWEEP_QUERIES = [f"title {t} {w}" for t in ("IX", "VI", "VII")
                 for w in ("findings", "purposes", "purpose", "sense", "policy")]
SWEEP_LIMIT = 100

UNIT_PREFIXES = [("spt", "subpart"), ("sch", "subchapter"), ("st", "subtitle"), ("pt", "part"),
                 ("ch", "chapter"), ("d", "division"), ("t", "title")]
SCOPE_WORDS = {"act": "law", "title": "title", "part": "part", "subtitle": "subtitle",
               "division": "division", "chapter": "chapter", "subchapter": "subchapter",
               "subpart": "subpart", "section": "section"}
