"""Merge a reviewer's confirmations and corrections (`data/review.json`) into the pipeline's
output (`data/pipeline.json`), writing `data/findings.json`.

review.json:
  reviewer, date, basis          who reviewed, when, against what
  statements: {id: {status, subject, note, kind?, scope?, scope_level?, lodging?}}
      status: confirmed | corrected | rejected
  links: [{statement, passage, relation, status, note}]
      status: confirmed | rejected | added (added links need relation and level)
  added_statements: [statement records the pipeline did not find]
  comparison: [{item, human, pipeline, cause}]
      cause: universe | detection | scope | link | lodging | data
"""
from __future__ import annotations

import json

from .api import ROOT

PIPELINE = ROOT / "data" / "pipeline.json"
REVIEW = ROOT / "data" / "review.json"
OUT = ROOT / "data" / "findings.json"


def merge() -> dict:
    data = json.loads(PIPELINE.read_text())
    review = json.loads(REVIEW.read_text()) if REVIEW.exists() else {}
    rs = review.get("statements", {})
    for st in data["statements"]:
        r = rs.get(st["identifier"])
        st["review"] = r or {"status": "unreviewed"}
        if r:
            st["pipeline"] = {k: st[k] for k in ("kind", "scope", "scope_level", "lodging") if k in r}
            for k in ("kind", "scope", "scope_level", "lodging"):
                if k in r:
                    st[k] = r[k]
    for added in review.get("added_statements", []):
        added.setdefault("detected_by", ["human"])
        added["review"] = {"status": "added", "note": added.pop("note", "")}
        added.setdefault("lodging", [])
        data["statements"].append(added)
    by_key = {(l["statement"], l["passage"], l["relation"]): l for l in data["links"]}
    for lr in review.get("links", []):
        key = (lr["statement"], lr["passage"], lr["relation"])
        if lr["status"] == "added":
            data["links"].append({**{k: v for k, v in lr.items() if k not in ("status", "note")},
                                  "review": {"status": "added", "note": lr.get("note", "")},
                                  "findable_here": lr.get("findable_here", False)})
        elif key in by_key:
            by_key[key]["review"] = {"status": lr["status"], "note": lr.get("note", "")}
    rejected = {st["identifier"] for st in data["statements"] if st["review"].get("status") == "rejected"}
    for l in data["links"]:
        l.setdefault("review", {"status": "unreviewed"})
        if l["statement"] in rejected:
            l["review"] = {"status": "rejected", "note": "the statement was rejected"}
    data["review"] = {k: review.get(k) for k in ("reviewer", "date", "basis")}
    data["comparison"] = review.get("comparison", [])
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    return data
