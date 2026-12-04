"""Cached GET requests to the US Code site and the Statutes at Large site.

Every response is saved under `data/cache/{site}/` as gzipped JSON (`url`, `status`, `body`), and
read from there on the next run. `FINDINGS_OFFLINE=1` refuses any request not in the cache, so a
build from a committed cache touches no network.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "cache"

SITES = {
    "usc": "https://uscode.linkedlegislation.org",
    "stat": "https://statutes.linkedlegislation.org",
}
TOKENS = {"usc": "USC_API_TOKEN", "stat": "STATUTES_API_TOKEN"}
USER_AGENT = "crowther-findings/0.1 (+https://github.com/aih/Crowther-vii-v-ix)"


class NotCached(RuntimeError):
    pass


class Client:
    def __init__(self, offline: bool | None = None, pace: float | None = None):
        env = os.environ.get("FINDINGS_OFFLINE")
        self.offline = ("lenient" if env == "lenient" else env == "1") if offline is None else offline
        self.missing: list[str] = []
        self.pace = pace
        self._last: dict[str, float] = {}
        self.fetched = 0
        self.hits = 0

    @staticmethod
    def url(site: str, path: str, params: dict | None = None) -> str:
        q = ("?" + urllib.parse.urlencode(params)) if params else ""
        return SITES[site] + urllib.parse.quote(path, safe="/:-_.~") + q

    @staticmethod
    def cache_file(site: str, path: str, params: dict | None = None) -> Path:
        key = path + ("?" + urllib.parse.urlencode(sorted(params.items())) if params else "")
        slug = re.sub(r"[^A-Za-z0-9]+", "_", key).strip("_")[:90]
        digest = hashlib.sha1(key.encode()).hexdigest()[:10]
        return CACHE / site / f"{slug}-{digest}.json.gz"

    def get(self, site: str, path: str, params: dict | None = None) -> tuple[int, object]:
        """(status, parsed JSON or text). A 404 is cached like a 200; other errors raise."""
        f = self.cache_file(site, path, params)
        if f.exists():
            self.hits += 1
            rec = json.loads(gzip.decompress(f.read_bytes()))
            return rec["status"], rec["body"]
        if self.offline == "lenient":
            self.missing.append(self.url(site, path, params))
            return 0, None
        if self.offline:
            raise NotCached(self.url(site, path, params))
        status, body = self._fetch(site, path, params)
        if status >= 500:
            return status, body                      # not cached: tried again on the next run
        f.parent.mkdir(parents=True, exist_ok=True)
        rec = {"url": self.url(site, path, params), "status": status, "body": body}
        f.write_bytes(gzip.compress(json.dumps(rec, ensure_ascii=False, sort_keys=True).encode(), mtime=0))
        return status, body

    def json(self, site: str, path: str, params: dict | None = None) -> dict | None:
        status, body = self.get(site, path, params)
        return body if status == 200 and isinstance(body, dict) else None

    def _fetch(self, site: str, path: str, params: dict | None) -> tuple[int, object]:
        token = os.environ.get(TOKENS[site])
        pace = self.pace if self.pace is not None else (0.15 if token else 1.0)
        wait = self._last.get(site, 0) + pace - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(self.url(site, path, params), headers=headers)
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    status, raw = r.status, r.read()
                break
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    status, raw = 404, e.read()
                    break
                if e.code in (429, 502, 503, 504) and attempt < 3:
                    time.sleep(float(e.headers.get("Retry-After") or 5 * (attempt + 1)))
                    continue
                if e.code >= 500:
                    self._last[site] = time.monotonic()
                    return e.code, None
                raise
        self._last[site] = time.monotonic()
        self.fetched += 1
        text = raw.decode("utf-8")
        try:
            return status, json.loads(text)
        except json.JSONDecodeError:
            return status, text
