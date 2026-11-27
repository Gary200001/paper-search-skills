# litsearch 最終版：完整檔案結構與逐檔原始碼

本文件收錄每個原始檔案的**完整內容**，可直接複製使用。

```text
litsearch_final/
├── README.md
├── config.example.ini
├── pyproject.toml
├── .gitignore
├── litsearch/__init__.py
├── litsearch/__main__.py
├── litsearch/cli.py
├── litsearch/client.py
├── litsearch/config.py
├── litsearch/core.py
├── litsearch/models.py
├── litsearch/output.py
├── litsearch/providers.py
├── scripts/acceptance_egor.py
├── tests/test_litsearch.py
```

## `README.md`

````markdown
# litsearch — academic literature discovery without LLM API calls

Python 3.10+ / Linux / `requests` (plus optional `pytest`). Search, filtering, DOI verification, DOI deduplication, citation discovery and exports are deterministic Python operations: **no LLM API requests**. Passing compact search results into an AI model later is a separate, potentially token-consuming step.

## Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[test]'
mkdir -p ~/.config/litsearch
cp config.example.ini ~/.config/litsearch/config.ini
# Edit config.ini and supply a real email and ideally a free OpenAlex API key.
pytest -q
```

OpenAlex deprecated the old `mailto` polite pool. The **free** OpenAlex API key is strongly recommended; a limited keyless quota may be available. Key sent via `Authorization: Bearer`. The contact email remains relevant to Unpaywall and Crossref. Semantic Scholar Graph API can be used without a key, but may throttle anonymous requests. Environment overrides: `LITSEARCH_EMAIL`, `OPENALEX_API_KEY`, `S2_API_KEY`, `LITSEARCH_CONFIG`, `LITSEARCH_CACHE_DIR`.

## CLI

```bash
litsearch search 'ethylene glycol oxidation' nickel cobalt --from-year 2019 --to-year 2026 --limit 50 --sources both --sort relevance --format all --out results/egor
litsearch search 'ethylene glycol oxidation' --from-year 2019 --include 'nickel|Ni' --include 'cobalt|Co' --exclude 'platinum|Pt' --oa --sort citations
litsearch related 10.1038/nature12373 --limit 20 --oa --out results/related
litsearch verify 10.1038/nature12373 10.5281/zenodo.1 --out results/doi_check.csv
python -m litsearch search 'ethylene glycol oxidation' nickel cobalt --from-year 2019
```

- A positional quoted multi-word term is quoted for OpenAlex phrase-oriented search, but Semantic Scholar receives the plain combined string. `--no-phrase` turns this off. Search terms need not occur verbatim in all returned papers: use explicit include/exclude rules for hard constraints.
- Each repeated `--include` condition is AND; alternatives separated by `|` are OR. `oxid*` is a prefix wildcard. All text filters are whole-word, case-insensitive, against title + abstract; `--exclude` conditions are OR. No abstract + include means excluded unless `--keep-no-abstract`. Beware: `Ni` can occur in an unrelated context; this is keyword filtering, not chemical named-entity recognition.
- `--type article|review` maps OpenAlex type and Semantic Scholar publicationTypes. Metadata classification can be incomplete or inconsistent across providers.
- `--sort relevance` combines source rankings with reciprocal rank fusion, not a single calibrated relevance score. `--sort citations` sorts on the highest citation count reported by either source. `--sort date` orders by publication date.
- Results include **CSV (full)** and compact **Markdown / JSONL** (short abstract, DOI, year, venue, citations, TLDR and OA link). `--format` chooses files; stdout is a machine-readable JSON summary, diagnostics go to stderr.
- `--oa` enriches only the selected final papers through Unpaywall, so a valid contact email is mandatory. The original OpenAlex/S2 OA URLs are retained when Unpaywall returns nothing.
- SQLite caching uses 24-hour TTL for searches and 7-day TTL for lookups by default. `--refresh` skips reading existing entries and writes fresh ones. Rate limiting, HTTP 429 retry with `Retry-After`, exponential backoff, limited network retry, 404 negative caching are included.
- DOI-only deduplication is the main rule; DOI-less papers can merge by sufficiently long normalized title, including into an existing DOI record. **Different preprint/publisher DOIs remain different records.**

## Exit codes

- `0`: successful search/related, or every DOI verified.
- `1`: at least one DOI fails validation or cannot currently be verified.
- `2`: invalid arguments, configuration, or all requested data providers failed.
- `3`: `search --require-all-sources` found no contribution from one or more requested sources in the final results.

`--require-all-sources` is strict: both providers must actually contribute at least one final record after filtering, deduplication and limiting. Warnings contain partial failures. A temporarily unavailable API is **never** treated as evidence of zero relevant papers.

## Real-network EGOR acceptance

Use `python scripts/acceptance_egor.py`. This runs:

```bash
litsearch search 'ethylene glycol oxidation' nickel cobalt \
  --from-year 2019 --to-year 2026 --sources both --limit 30 \
  --require-all-sources --format all --out results/egor
```

The script checks the command's JSON summary and exit code and confirms **both** `openalex` and `semantic_scholar` contribute to final results. This is a real-network smoke test, distinct from the offline pytest mock tests. Anonymous Semantic Scholar throttling or exhausted OpenAlex quota can make live acceptance fail; check `warnings` instead of fabricating results.

## API documentation

- OpenAlex: https://help.openalex.org/api/authentication/ and https://help.openalex.org/api/searching/
- Semantic Scholar: https://api.semanticscholar.org/api-docs/ and https://api.semanticscholar.org/api-docs/recommendations
- Crossref: https://api.crossref.org/swagger-ui/index.html
- DOI Registration Agency: https://www.doi.org/the-identifier/resources/factsheets/doi-resolution-documentation
- Unpaywall: https://unpaywall.org/products/api

## Known limitations

- An API citation count is **not** an experimentally validated claim. The merged maximum is approximate and source-dependent.
- Review/article classification is provider metadata, not peer-reviewed adjudication.
- `verify` checks Crossref first and then the DOI registration agency, not actual paper content or claims. `not_in_crossref`/`registration_unknown` means inconclusive, not invalid.
- Semantic Scholar TLDR is missing for many records; absence is represented by an empty value.
- No PDF download/parsing, full-text mining, or automatic extraction of E@10 mA cm-2, Tafel slope, electrolyte concentration or product FE. Missing experimental values must not be invented.
````

## `config.example.ini`

```ini
[litsearch]
# Contact email: used for Crossref polite pool, Unpaywall (required for --oa) and User-Agent.
email = contact@example.invalid
# OpenAlex now REQUIRES a free API key (https://openalex.org/settings/api).
# Without one you only get a tiny test budget, then HTTP 409/429.
openalex_api_key =
# Optional Semantic Scholar key (raises the shared anonymous limit).
s2_api_key =
cache_dir = ~/.cache/litsearch
cache_ttl_hours = 168
search_ttl_hours = 24
timeout_seconds = 20
max_retries = 3
retry_max_seconds = 20
s2_min_interval_seconds = 1.0
```

## `pyproject.toml`

```toml
[build-system]
requires = ["setuptools>=61"]
build-backend = "setuptools.build_meta"

[project]
name = "litsearch-cli"
version = "0.2.0"
description = "No-LLM academic literature CLI (OpenAlex, Semantic Scholar, Crossref, Unpaywall)"
requires-python = ">=3.10"
dependencies = ["requests>=2.28,<3"]

[project.optional-dependencies]
test = ["pytest>=7"]

[project.scripts]
litsearch = "litsearch.cli:main"

[tool.setuptools.packages.find]
include = ["litsearch*"]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
```

## `.gitignore`

```text
.venv/
__pycache__/
.pytest_cache/
*.pyc
*.egg-info/
results/
config.ini
```

## `litsearch/__init__.py`

```python
"""Academic literature discovery without LLM API calls."""
__version__ = "0.2.0"
```

## `litsearch/__main__.py`

```python
import sys
from .cli import main

sys.exit(main())
```

## `litsearch/cli.py`

```python
"""Command line entry point. stdout = one JSON summary; diagnostics = stderr."""
import argparse
import csv
import json
import logging
import sys
from pathlib import Path

from .client import APIError, Cache, Client
from .config import load_config, valid_contact_email
from .core import related, search
from .models import Query
from .output import export
from .providers import crossref_verify

FORMATS = ("csv", "md", "jsonl", "all")


def build_parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--config", help="path to config.ini")
    common.add_argument("--verbose", action="store_true")
    common.add_argument("--refresh", action="store_true", help="ignore cached responses (still re-cache)")

    p = argparse.ArgumentParser(prog="litsearch", description="Literature search without LLM calls")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("search", parents=[common], help="search OpenAlex and/or Semantic Scholar")
    s.add_argument("query", nargs="+", help='terms; a quoted multi-word argument is a phrase, e.g. "ethylene glycol oxidation" nickel cobalt')
    s.add_argument("--no-phrase", action="store_true", help="do not quote multi-word terms for OpenAlex")
    s.add_argument("--from-year", type=int)
    s.add_argument("--to-year", type=int)
    s.add_argument("--min-citations", type=int, default=0)
    s.add_argument("--type", choices=("all", "article", "review"), default="all")
    s.add_argument("--limit", type=int, default=50)
    s.add_argument("--sort", choices=("relevance", "citations", "date"), default="relevance")
    s.add_argument("--sources", choices=("both", "openalex", "s2"), default="both")
    s.add_argument("--include", action="append", default=[],
                   help="must match title/abstract; repeat = AND; 'a|b' = either; 'oxid*' = prefix")
    s.add_argument("--exclude", action="append", default=[], help="reject if matched (same syntax); repeat = OR")
    s.add_argument("--keep-no-abstract", action="store_true",
                   help="do not drop papers lacking an abstract because of --include")
    s.add_argument("--require-all-sources", action="store_true", help="exit 3 if a selected source contributes nothing")
    s.add_argument("--oa", action="store_true", help="add free full-text links via Unpaywall")
    s.add_argument("--format", choices=FORMATS, default="all")
    s.add_argument("--abstract-chars", type=int, default=360)
    s.add_argument("--out", default="results/litsearch", help="output path without extension")

    r = sub.add_parser("related", parents=[common], help="recommended + citing papers for a DOI")
    r.add_argument("doi")
    r.add_argument("--limit", type=int, default=20)
    r.add_argument("--oa", action="store_true")
    r.add_argument("--format", choices=FORMATS, default="all")
    r.add_argument("--abstract-chars", type=int, default=360)
    r.add_argument("--out", default="results/related")

    v = sub.add_parser("verify", parents=[common], help="verify DOIs (Crossref, then doi.org agency lookup)")
    v.add_argument("doi", nargs="+")
    v.add_argument("--out", help="optional CSV path")
    return p


def _summary(outcome, files):
    return {"count": len(outcome.papers), "files": files, "fetched": outcome.fetched,
            "in_result": outcome.in_result, "without_abstract": outcome.without_abstract,
            "warnings": outcome.warnings}


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.WARNING, format="%(levelname)s %(message)s")
    try:
        cfg = load_config(args.config)
        if getattr(args, "oa", False) and not valid_contact_email(cfg.email):
            raise ValueError("--oa needs a real contact email (config.ini or LITSEARCH_EMAIL); placeholders are rejected")
    except ValueError as exc:
        print(f"litsearch: {exc}", file=sys.stderr)
        return 2
    cache = Cache(cfg.cache_dir, cfg.cache_ttl_hours)
    client = Client(cfg, cache=cache, refresh=args.refresh)
    try:
        if args.command == "search":
            q = Query(terms=args.query, from_year=args.from_year, to_year=args.to_year,
                      min_citations=args.min_citations, kind=args.type, sort=args.sort, phrase=not args.no_phrase)
            res = search(client, q, args.limit, args.include, args.exclude, args.keep_no_abstract,
                         args.sources, args.oa)
            files = export(res.papers, args.out, args.format, args.abstract_chars)
            print(json.dumps(_summary(res, files), ensure_ascii=False))
            for w in res.warnings:
                print(f"litsearch: warning: {w}", file=sys.stderr)
            if args.require_all_sources:
                wanted = {"both": ["openalex", "semantic_scholar"], "openalex": ["openalex"],
                          "s2": ["semantic_scholar"]}[args.sources]
                if any(res.in_result.get(n, 0) == 0 for n in wanted):
                    return 3
            return 0
        if args.command == "related":
            res = related(client, args.doi, args.limit, args.oa)
            files = export(res.papers, args.out, args.format, args.abstract_chars)
            print(json.dumps(_summary(res, files), ensure_ascii=False))
            return 0
        # verify
        records = []
        for doi in args.doi:
            try:
                records.append(crossref_verify(client, doi))
            except APIError as exc:
                records.append({"doi": doi, "valid": None, "status": f"api_error: {exc}", "agency": "",
                                "title": "", "year": "", "journal": ""})
        if args.out:
            path = Path(args.out).expanduser()
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(records[0]))
                w.writeheader()
                w.writerows(records)
        print(json.dumps(records, ensure_ascii=False, indent=1))
        return 0 if all(r["valid"] is True for r in records) else 1
    except (APIError, ValueError) as exc:
        print(f"litsearch: {exc}", file=sys.stderr)
        return 2
    finally:
        cache.close()
```

## `litsearch/client.py`

```python
"""HTTP client: SQLite response cache, retry/backoff, per-source throttling.

Named client.py (not http.py) on purpose: a module called http.py inside a package
shadows the stdlib `http` when someone runs a file in that directory directly,
which breaks `requests`.
"""
import hashlib
import json
import logging
import random
import sqlite3
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import requests

log = logging.getLogger(__name__)
RETRY_STATUS = (429, 500, 502, 503, 504)
MISS = object()
HINTS = {
    "openalex": "OpenAlex requires a free API key: set openalex_api_key / OPENALEX_API_KEY "
                "(https://openalex.org/settings/api); the keyless budget is tiny.",
}


class APIError(RuntimeError):
    pass


class Cache:
    def __init__(self, directory, ttl_hours=168.0):
        path = Path(directory).expanduser()
        path.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path / "responses.sqlite3", timeout=30)
        self.conn.execute("CREATE TABLE IF NOT EXISTS responses (key TEXT PRIMARY KEY, stored REAL, body TEXT)")
        self.ttl = ttl_hours * 3600

    def get(self, key, ttl=None):
        """Return the cached value (may be None = cached 404) or MISS."""
        row = self.conn.execute("SELECT stored, body FROM responses WHERE key=?", (key,)).fetchone()
        if row and time.time() - row[0] < (self.ttl if ttl is None else ttl):
            return json.loads(row[1])["v"]
        return MISS

    def put(self, key, value):
        self.conn.execute("INSERT OR REPLACE INTO responses(key, stored, body) VALUES (?,?,?)",
                          (key, time.time(), json.dumps({"v": value})))
        self.conn.commit()

    def close(self):
        self.conn.close()


def retry_delay(value, fallback):
    """Parse a Retry-After header (seconds or HTTP date)."""
    if not value:
        return fallback
    try:
        return max(0.0, float(value))
    except ValueError:
        try:
            return max(0.0, (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds())
        except (ValueError, TypeError, OverflowError):
            return fallback


class Client:
    # Params that identify the caller, not the query: excluded from the cache key.
    NON_KEY_PARAMS = {"mailto", "email", "api_key"}

    def __init__(self, config, session=None, cache=None, refresh=False):
        self.cfg = config
        self.session = session or requests.Session()
        self.cache = cache if cache is not None else Cache(config.cache_dir)
        self.refresh = refresh          # bypass cache reads (still writes)
        self._last = {}
        self.warnings = []
        self._warned_openalex = False
        self.session.headers.update({
            "User-Agent": f"litsearch/0.2 (mailto:{config.email or 'unknown@example.invalid'})",
            "Accept": "application/json"})

    def _headers(self, source):
        if source == "openalex":
            if self.cfg.openalex_api_key:
                return {"Authorization": f"Bearer {self.cfg.openalex_api_key}"}
            if not self._warned_openalex:
                log.warning("No OpenAlex API key configured; keyless budget is tiny. " + HINTS["openalex"])
                self._warned_openalex = True
        if source == "s2" and self.cfg.s2_api_key:
            return {"x-api-key": self.cfg.s2_api_key}
        return {}

    def _throttle(self, source):
        gap = self.cfg.s2_min_interval_seconds if source == "s2" else 0.0
        wait = gap - (time.monotonic() - self._last.get(source, -1e9))
        if wait > 0:
            time.sleep(wait)
        self._last[source] = time.monotonic()

    def _backoff(self, attempt):
        return min(self.cfg.retry_max_seconds, 2 ** attempt + random.random())

    @classmethod
    def _key(cls, url, params):
        items = sorted((str(k), str(v)) for k, v in params.items() if k not in cls.NON_KEY_PARAMS)
        return hashlib.sha256(json.dumps([url, items]).encode()).hexdigest()

    def get(self, url, params=None, *, source="generic", missing_ok=False, ttl_hours=None):
        params = {k: v for k, v in (params or {}).items() if v not in (None, "")}
        key = self._key(url, params)
        ttl = (self.cfg.cache_ttl_hours if ttl_hours is None else ttl_hours) * 3600
        if not self.refresh:
            hit = self.cache.get(key, ttl)
            if hit is not MISS and (hit is not None or missing_ok):
                return hit
        headers = self._headers(source)
        hint = HINTS.get(source, "")
        for attempt in range(self.cfg.max_retries + 1):
            last = attempt == self.cfg.max_retries
            self._throttle(source)
            try:
                resp = self.session.get(url, params=params, headers=headers, timeout=self.cfg.timeout_seconds)
            except requests.RequestException as exc:
                if last:
                    raise APIError(f"{source}: network failure ({type(exc).__name__}: {str(exc)[:120]})") from exc
                time.sleep(self._backoff(attempt))
                continue
            code = resp.status_code
            if code == 404 and missing_ok:
                self.cache.put(key, None)
                return None
            if code in RETRY_STATUS:
                header = resp.headers.get("Retry-After")
                wait = retry_delay(header, self._backoff(attempt))
                if last:
                    raise APIError(f"{source} HTTP {code} (retries exhausted) {hint}".strip())
                if header and wait > self.cfg.retry_max_seconds:
                    raise APIError(f"{source} HTTP {code}: Retry-After {wait:.0f}s exceeds cap "
                                   f"{self.cfg.retry_max_seconds:.0f}s; try later {hint}".strip())
                time.sleep(min(wait, self.cfg.retry_max_seconds))
                continue
            if not resp.ok:
                raise APIError(f"{source} HTTP {code}: {resp.text[:200]} {hint if code in (401, 403, 409) else ''}".strip())
            try:
                data = resp.json()
            except ValueError as exc:
                raise APIError(f"{source}: invalid JSON") from exc
            self.cache.put(key, data)
            return data
        raise APIError(f"{source}: request failed")  # pragma: no cover
```

## `litsearch/config.py`

```python
"""INI configuration (stdlib only) with environment-variable overrides."""
import configparser
import os
from dataclasses import dataclass, fields
from pathlib import Path


@dataclass
class Config:
    email: str = ""
    openalex_api_key: str = ""
    s2_api_key: str = ""
    cache_dir: str = str(Path.home() / ".cache" / "litsearch")
    cache_ttl_hours: float = 168.0      # Crossref / Unpaywall / lookups
    search_ttl_hours: float = 24.0      # search / citing / recommendation queries
    timeout_seconds: float = 20.0
    max_retries: int = 3
    retry_max_seconds: float = 20.0     # cap for one sleep; longer Retry-After => fail fast
    s2_min_interval_seconds: float = 1.0


def valid_contact_email(email: str) -> bool:
    """Reject empty values and obvious placeholders (Unpaywall rejects example.* addresses)."""
    if "@" not in email:
        return False
    domain = email.rsplit("@", 1)[1].lower()
    return "." in domain and not domain.startswith("example.")


def load_config(path=None) -> Config:
    cfg = Config()
    explicit = path or os.environ.get("LITSEARCH_CONFIG")
    p = Path(explicit).expanduser() if explicit else Path.home() / ".config" / "litsearch" / "config.ini"
    if explicit and not p.exists():
        raise ValueError(f"config file not found: {p}")
    if p.exists():
        parser = configparser.ConfigParser()
        parser.read(p, encoding="utf-8")
        section = parser["litsearch"] if parser.has_section("litsearch") else {}
        for f in fields(cfg):
            raw = section.get(f.name)
            if raw is None or not raw.strip():
                continue
            try:
                setattr(cfg, f.name, type(getattr(cfg, f.name))(raw.strip()))
            except ValueError as exc:
                raise ValueError(f"bad value for '{f.name}' in {p}: {raw!r}") from exc
    cfg.email = os.getenv("LITSEARCH_EMAIL", cfg.email)
    cfg.openalex_api_key = os.getenv("OPENALEX_API_KEY", cfg.openalex_api_key)
    cfg.s2_api_key = os.getenv("S2_API_KEY", cfg.s2_api_key)
    cfg.cache_dir = os.getenv("LITSEARCH_CACHE_DIR", cfg.cache_dir)
    return cfg
```

## `litsearch/core.py`

```python
"""Search orchestration: fetch -> fuse -> merge -> filter -> rank -> OA enrichment."""
import logging
import re
from dataclasses import dataclass, field

from .client import APIError
from .models import Paper, Query, merge_papers, normalize_doi
from .providers import (openalex_citing, openalex_search, s2_citations, s2_recommendations,
                        s2_search, unpaywall_lookup)

log = logging.getLogger(__name__)
RRF_K = 60  # reciprocal-rank-fusion constant


@dataclass
class Outcome:
    papers: list
    fetched: dict = field(default_factory=dict)     # source -> records fetched before merge
    warnings: list = field(default_factory=list)

    @property
    def in_result(self) -> dict:
        names = {s for p in self.papers for s in p.sources} | set(self.fetched)
        return {n: sum(n in p.sources for p in self.papers) for n in sorted(names)}

    @property
    def without_abstract(self) -> int:
        return sum(not p.abstract for p in self.papers)


# ---------- text filters ----------
def _term_regex(term: str):
    """'a|b' = either; trailing '*' = prefix wildcard; otherwise whole-word, case-insensitive."""
    parts = []
    for alt in (a.strip() for a in term.split("|")):
        if not alt:
            continue
        body = re.escape(alt.rstrip("*"))
        parts.append(r"(?<!\w)" + body + (r"\w*" if alt.endswith("*") else r"(?!\w)"))
    return re.compile("|".join(parts), re.I) if parts else None


def matches(paper: Paper, includes=(), excludes=(), keep_no_abstract=False) -> bool:
    text = f"{paper.title} {paper.abstract}"
    for term in excludes:
        rx = _term_regex(term)
        if rx and rx.search(text):
            return False
    if keep_no_abstract and not paper.abstract:
        return True      # cannot judge include-terms without an abstract
    for term in includes:
        rx = _term_regex(term)
        if rx and not rx.search(text):
            return False
    return True


def rank(papers, sort="relevance") -> list:
    if sort == "citations":
        return sorted(papers, key=lambda p: (p.citations, p.score), reverse=True)
    if sort == "date":
        return sorted(papers, key=lambda p: (p.publication_date or (f"{p.year}-00-00" if p.year else ""),
                                             p.citations), reverse=True)
    return sorted(papers, key=lambda p: (p.score, p.citations), reverse=True)


def _assign_rrf(papers):
    for i, p in enumerate(papers):
        p.score = 1.0 / (RRF_K + i + 1)


# ---------- OA enrichment ----------
def apply_oa(client, papers, warnings) -> None:
    failed = 0
    for p in papers:
        if not p.doi:
            continue
        try:
            landing, pdf = unpaywall_lookup(client, p.doi)
        except APIError as exc:
            failed += 1
            log.warning("Unpaywall %s: %s", p.doi, exc)
            continue
        p.oa_url = landing or p.oa_url      # never overwrite known links with empty
        p.pdf_url = pdf or p.pdf_url
    if failed:
        warnings.append(f"unpaywall: {failed} lookup(s) failed")


# ---------- commands ----------
def search(client, q: Query, limit=50, includes=(), excludes=(), keep_no_abstract=False,
           sources="both", oa=False) -> Outcome:
    if not q.plain:
        raise ValueError("empty search query")
    if limit < 1:
        raise ValueError("limit must be >= 1")
    if q.from_year and q.to_year and q.from_year > q.to_year:
        raise ValueError("from-year is after to-year")
    # Overfetch only when local text filtering can discard candidates.
    fetch = min(300, limit * 3) if (includes or excludes) else limit
    runners = []
    if sources in ("both", "openalex"):
        runners.append(("openalex", openalex_search))
    if sources in ("both", "s2"):
        runners.append(("semantic_scholar", s2_search))
    out = Outcome(papers=[])
    pool, failed = [], 0
    for name, fn in runners:
        try:
            got = fn(client, q, fetch)
        except APIError as exc:
            failed += 1
            out.fetched[name] = 0
            out.warnings.append(f"{name}: {exc}")
            log.warning("%s failed: %s", name, exc)
            continue
        _assign_rrf(got)                 # per-source rank -> comparable fused score
        out.fetched[name] = len(got)
        pool.extend(got)
    if failed == len(runners):
        raise APIError("all selected providers failed: " + " | ".join(out.warnings))
    out.warnings.extend(getattr(client, "warnings", []))
    papers = []
    for p in merge_papers(pool):
        if q.from_year and not (p.year and p.year >= q.from_year):
            continue
        if q.to_year and (not p.year or p.year > q.to_year):
            continue
        if p.citations < q.min_citations:
            continue
        if matches(p, includes, excludes, keep_no_abstract):
            papers.append(p)
    out.papers = rank(papers, q.sort)[:limit]
    if oa:   # only for the final list, not for discarded candidates
        apply_oa(client, out.papers, out.warnings)
    return out


def related(client, doi, limit=20, oa=False) -> Outcome:
    doi = normalize_doi(doi)
    if not doi:
        raise ValueError("invalid DOI")
    out = Outcome(papers=[])
    attempts = failures = 0

    def run(label, fn):
        nonlocal attempts, failures
        attempts += 1
        try:
            return fn(client, doi, 100 if label != "recommended" else limit)
        except APIError as exc:
            failures += 1
            out.warnings.append(f"{label}: {exc}")
            return []

    recs = run("recommended", s2_recommendations)
    cites = run("citing(semantic_scholar)", s2_citations)
    if not cites:
        cites = run("citing(openalex)", openalex_citing)
    _assign_rrf(recs)
    for p in recs:
        p.relation = ["recommended"]
    for p in cites:
        p.relation = ["citing"]
    cites = sorted(cites, key=lambda p: p.citations, reverse=True)[:limit]
    out.fetched = {"recommended": len(recs), "citing": len(cites)}
    if failures == attempts:
        raise APIError("all providers failed: " + " | ".join(out.warnings))
    out.warnings.extend(getattr(client, "warnings", []))
    out.papers = merge_papers(recs[:limit] + cites)
    if oa:
        apply_oa(client, out.papers, out.warnings)
    return out
```

## `litsearch/models.py`

```python
"""Normalized paper model, DOI handling, and deterministic merging."""
import re
from dataclasses import dataclass, field, replace
from urllib.parse import unquote

DOI_PREFIX = re.compile(r"^(?:(?:https?://)?(?:dx\.)?doi\.org/|doi:\s*)", re.I)
DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$")
MIN_TITLE_KEY = 20  # shorter titles are too generic to merge on


def normalize_doi(value) -> str:
    if not value:
        return ""
    s = DOI_PREFIX.sub("", str(value).strip(), count=1)
    if "%" in s:
        s = unquote(s)
    s = s.strip().rstrip(".,;").lower()
    return s if DOI_RE.fullmatch(s) else ""


def abstract_from_index(index) -> str:
    """Rebuild OpenAlex abstract_inverted_index ({word: [positions]})."""
    if not index:
        return ""
    words = {}
    for word, positions in index.items():
        for pos in positions or []:
            if isinstance(pos, int) and pos >= 0:
                words[pos] = word
    return " ".join(words[i] for i in sorted(words))


def title_key(title: str) -> str:
    return re.sub(r"[\W_]+", "", (title or "").casefold())


@dataclass
class Query:
    terms: list
    from_year: int | None = None
    to_year: int | None = None
    min_citations: int = 0
    kind: str = "all"            # all | article | review
    sort: str = "relevance"      # relevance | citations | date
    phrase: bool = True          # multi-word terms become quoted phrases for OpenAlex

    @property
    def plain(self) -> str:
        return " ".join(t.strip() for t in self.terms if t.strip())

    @property
    def phrased(self) -> str:
        if not self.phrase:
            return self.plain
        return " ".join(f'"{t.strip()}"' if " " in t.strip() else t.strip() for t in self.terms if t.strip())


@dataclass
class Paper:
    title: str = ""
    year: int = 0
    journal: str = ""
    doi: str = ""
    citations: int = 0
    publication_date: str = ""
    paper_type: str = ""
    oa_url: str = ""
    pdf_url: str = ""
    tldr: str = ""
    abstract: str = ""
    sources: list = field(default_factory=list)
    relation: list = field(default_factory=list)   # recommended / citing (related command)
    retracted: bool = False
    s2_id: str = ""
    openalex_id: str = ""
    score: float = 0.0                              # reciprocal-rank-fusion score

    @property
    def oa_link(self) -> str:
        return self.pdf_url or self.oa_url


FILL_IF_EMPTY = ("title", "year", "journal", "publication_date", "paper_type",
                 "oa_url", "pdf_url", "tldr", "s2_id", "openalex_id")


def _absorb(base: Paper, p: Paper) -> None:
    for attr in FILL_IF_EMPTY:
        if not getattr(base, attr) and getattr(p, attr):
            setattr(base, attr, getattr(p, attr))
    if len(p.abstract) > len(base.abstract):
        base.abstract = p.abstract
    base.citations = max(base.citations, p.citations)
    base.score += p.score
    base.retracted = base.retracted or p.retracted
    base.sources = list(dict.fromkeys(base.sources + p.sources))
    base.relation = list(dict.fromkeys(base.relation + p.relation))


def merge_papers(papers) -> list:
    """Merge by DOI; DOI-less records merge by (long) normalized title. First-seen order kept.

    Limitation: a preprint and its published version carry different DOIs and stay separate.
    """
    merged: dict = {}
    for p in papers:
        tk = title_key(p.title)
        if p.doi:
            key = "doi:" + p.doi
        elif len(tk) >= MIN_TITLE_KEY:
            key = "title:" + tk
        else:
            key = "id:" + (p.s2_id or p.openalex_id or tk or str(id(p)))
        if key in merged:
            _absorb(merged[key], p)
        else:
            merged[key] = replace(p, sources=list(p.sources), relation=list(p.relation))
    # Second pass: fold DOI-less records into a DOI record with the same long title.
    by_title = {title_key(p.title): k for k, p in merged.items()
                if k.startswith("doi:") and len(title_key(p.title)) >= MIN_TITLE_KEY}
    for key in [k for k in merged if k.startswith("title:")]:
        target = by_title.get(key[6:])
        if target:
            _absorb(merged[target], merged.pop(key))
    return list(merged.values())
```

## `litsearch/output.py`

```python
"""CSV (full) plus compact Markdown/JSONL meant to be handed to an AI agent."""
import csv
import json
from pathlib import Path

CSV_FIELDS = ["title", "year", "journal", "doi", "citations", "publication_date", "paper_type",
              "oa_url", "pdf_url", "tldr", "abstract", "sources", "relation", "retracted",
              "openalex_id", "s2_id", "score"]


def truncate(text: str, n: int) -> str:
    text = " ".join((text or "").split())
    if n <= 0:
        return ""
    if len(text) <= n:
        return text
    cut = text[:n].rsplit(" ", 1)[0] or text[:n]
    return cut.rstrip(" ,;:.") + "…"


def full_record(p) -> dict:
    return {"title": p.title, "year": p.year or "", "journal": p.journal, "doi": p.doi,
            "citations": p.citations, "publication_date": p.publication_date, "paper_type": p.paper_type,
            "oa_url": p.oa_url, "pdf_url": p.pdf_url, "tldr": p.tldr, "abstract": p.abstract,
            "sources": ",".join(p.sources), "relation": ",".join(p.relation), "retracted": p.retracted,
            "openalex_id": p.openalex_id, "s2_id": p.s2_id, "score": round(p.score, 5)}


def compact_record(p, abstract_chars=360) -> dict:
    """Only what an agent needs; empty values are dropped to save tokens."""
    d = {"title": " ".join(p.title.split()), "year": p.year or None, "journal": p.journal, "doi": p.doi,
         "citations": p.citations, "oa": p.oa_link, "tldr": " ".join(p.tldr.split()),
         "abstract": truncate(p.abstract, abstract_chars)}
    if p.relation:
        d["relation"] = ",".join(p.relation)
    if p.retracted:
        d["retracted"] = True
    return {k: v for k, v in d.items() if v not in ("", None)}


def export(papers, out, fmt="all", abstract_chars=360) -> list:
    base = Path(out).expanduser()
    base.parent.mkdir(parents=True, exist_ok=True)
    made = []

    def target(ext):   # not with_suffix(): 'results/run.v2' must stay 'run.v2.csv'
        return base.parent / (base.name + ext)

    if fmt in ("csv", "all"):
        path = target(".csv")
        with path.open("w", encoding="utf-8-sig", newline="") as f:   # BOM: opens cleanly in Excel
            w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
            w.writeheader()
            w.writerows(full_record(p) for p in papers)
        made.append(str(path))
    if fmt in ("jsonl", "all"):
        path = target(".jsonl")
        with path.open("w", encoding="utf-8") as f:
            for p in papers:
                f.write(json.dumps(compact_record(p, abstract_chars), ensure_ascii=False) + "\n")
        made.append(str(path))
    if fmt in ("md", "all"):
        path = target(".md")
        with path.open("w", encoding="utf-8") as f:
            for i, p in enumerate(papers, 1):
                r = compact_record(p, abstract_chars)
                head = f"{i}. **{r.get('title', '?')}**"
                meta = [str(r["year"]) if "year" in r else None, r.get("journal"),
                        f"cited {r['citations']}", f"doi:{r['doi']}" if "doi" in r else "no DOI",
                        r.get("relation"), "RETRACTED" if r.get("retracted") else None]
                f.write(head + " — " + " · ".join(m for m in meta if m) + "\n")
                for label, key in (("OA", "oa"), ("TLDR", "tldr"), ("Abs", "abstract")):
                    if key in r:
                        f.write(f"   {label}: {r[key]}\n")
        made.append(str(path))
    return made
```

## `litsearch/providers.py`

```python
"""Adapters: OpenAlex, Semantic Scholar, Crossref (+doi.org RA lookup), Unpaywall."""
import logging
from urllib.parse import quote

from .client import APIError
from .models import Paper, Query, abstract_from_index, normalize_doi

log = logging.getLogger(__name__)

OPENALEX = "https://api.openalex.org/works"
S2 = "https://api.semanticscholar.org/graph/v1"
S2_REC = "https://api.semanticscholar.org/recommendations/v1"
CROSSREF = "https://api.crossref.org/works"
UNPAYWALL = "https://api.unpaywall.org/v2"
DOI_RA = "https://doi.org/doiRA"

OPENALEX_SELECT = ("id,doi,display_name,publication_year,publication_date,type,cited_by_count,"
                   "abstract_inverted_index,primary_location,best_oa_location,open_access,is_retracted")
S2_FIELDS = ("paperId,externalIds,title,year,publicationDate,venue,journal,citationCount,"
             "abstract,tldr,openAccessPdf,publicationTypes")
S2_TYPE = {"article": "JournalArticle", "review": "Review"}


# ---------- parsers ----------
def from_openalex(obj) -> Paper:
    best = obj.get("best_oa_location") or {}
    source = (obj.get("primary_location") or {}).get("source") or {}
    return Paper(
        title=obj.get("display_name") or obj.get("title") or "",
        year=obj.get("publication_year") or 0,
        journal=source.get("display_name") or "",
        doi=normalize_doi(obj.get("doi")),
        citations=obj.get("cited_by_count") or 0,
        publication_date=obj.get("publication_date") or "",
        paper_type=obj.get("type") or "",
        oa_url=best.get("landing_page_url") or (obj.get("open_access") or {}).get("oa_url") or "",
        pdf_url=best.get("pdf_url") or "",
        abstract=abstract_from_index(obj.get("abstract_inverted_index")),
        retracted=bool(obj.get("is_retracted")),
        openalex_id=obj.get("id") or "",
        sources=["openalex"])


def from_s2(obj) -> Paper:
    journal = obj.get("journal") if isinstance(obj.get("journal"), dict) else {}
    tldr = obj.get("tldr") if isinstance(obj.get("tldr"), dict) else {}
    pdf = obj.get("openAccessPdf") if isinstance(obj.get("openAccessPdf"), dict) else {}
    return Paper(
        title=obj.get("title") or "",
        year=obj.get("year") or 0,
        journal=journal.get("name") or obj.get("venue") or "",
        doi=normalize_doi((obj.get("externalIds") or {}).get("DOI")),
        citations=obj.get("citationCount") or 0,
        publication_date=obj.get("publicationDate") or "",
        paper_type=",".join(obj.get("publicationTypes") or []),
        pdf_url=pdf.get("url") or "",
        tldr=tldr.get("text") or "",
        abstract=obj.get("abstract") or "",
        s2_id=obj.get("paperId") or "",
        sources=["semantic_scholar"])


# ---------- OpenAlex ----------
def openalex_search(client, q: Query, limit: int) -> list:
    filters = []
    if q.from_year:
        filters.append(f"from_publication_date:{q.from_year}-01-01")
    if q.to_year:
        filters.append(f"to_publication_date:{q.to_year}-12-31")
    if q.min_citations > 0:   # OpenAlex numeric filters support > and <, not >=
        filters.append(f"cited_by_count:>{q.min_citations - 1}")
    if q.kind != "all":
        filters.append(f"type:{q.kind}")
    per_page = min(100, limit)    # constant per_page keeps page offsets aligned
    params = {"search": q.phrased, "select": OPENALEX_SELECT, "per_page": per_page,
              "filter": ",".join(filters) or None,
              "sort": {"citations": "cited_by_count:desc", "date": "publication_date:desc"}.get(q.sort)}
    out, page = [], 1
    while len(out) < limit:
        try:
            data = client.get(OPENALEX, {**params, "page": page}, source="openalex",
                              ttl_hours=client.cfg.search_ttl_hours)
        except APIError:
            if out:           # keep what earlier pages returned
                warning = f"OpenAlex page {page} failed; returning {len(out)} partial results"
                log.warning(warning)
                client.warnings.append(warning)
                break
            raise
        batch = data.get("results") or []
        out.extend(from_openalex(o) for o in batch)
        if len(batch) < per_page:
            break
        page += 1
    return out[:limit]


def openalex_citing(client, doi, limit=20) -> list:
    doi = normalize_doi(doi)
    work = client.get(f"{OPENALEX}/https://doi.org/{quote(doi, safe='/:()')}", {"select": "id"},
                      source="openalex", missing_ok=True)
    wid = ((work or {}).get("id") or "").rsplit("/", 1)[-1]
    if not wid:
        return []
    data = client.get(OPENALEX, {"filter": f"cites:{wid}", "select": OPENALEX_SELECT,
                                 "sort": "cited_by_count:desc", "per_page": min(100, limit)},
                      source="openalex", ttl_hours=client.cfg.search_ttl_hours)
    return [from_openalex(o) for o in data.get("results") or []][:limit]


# ---------- Semantic Scholar ----------
def _s2_id(doi):  # DOI keeps its slash raw in the path, as in the official examples
    return "DOI:" + quote(normalize_doi(doi), safe="/:()")


def s2_search(client, q: Query, limit: int) -> list:
    if q.from_year or q.to_year:
        year = f"{q.from_year or ''}-{q.to_year or ''}" if q.from_year != q.to_year else str(q.from_year)
    else:
        year = None
    per_page = min(100, limit)
    params = {"query": q.plain, "fields": S2_FIELDS, "year": year, "limit": per_page,
              "minCitationCount": q.min_citations or None, "publicationTypes": S2_TYPE.get(q.kind)}
    out, offset = [], 0
    while len(out) < limit and offset < 1000:      # S2 search window is limited to 1000
        try:
            data = client.get(f"{S2}/paper/search", {**params, "offset": offset}, source="s2",
                              ttl_hours=client.cfg.search_ttl_hours)
        except APIError:
            if out:
                warning = f"Semantic Scholar offset {offset} failed; returning {len(out)} partial results"
                log.warning(warning)
                client.warnings.append(warning)
                break
            raise
        batch = data.get("data") or []
        out.extend(from_s2(o) for o in batch)
        if len(batch) < per_page or not data.get("next"):
            break
        offset += len(batch)
    return out[:limit]


def s2_citations(client, doi, limit=20) -> list:
    data = client.get(f"{S2}/paper/{_s2_id(doi)}/citations", {"fields": ",".join("citingPaper." + f for f in S2_FIELDS.split(",")), "limit": min(100, limit)},
                      source="s2", missing_ok=True, ttl_hours=client.cfg.search_ttl_hours)
    return [from_s2(x["citingPaper"]) for x in (data or {}).get("data", []) if x.get("citingPaper")]


def s2_recommendations(client, doi, limit=20) -> list:
    data = client.get(f"{S2_REC}/papers/forpaper/{_s2_id(doi)}", {"fields": S2_FIELDS, "limit": min(100, limit)},
                      source="s2", missing_ok=True, ttl_hours=client.cfg.search_ttl_hours)
    return [from_s2(x) for x in (data or {}).get("recommendedPapers", [])]


# ---------- Crossref / doi.org / Unpaywall ----------
def _first_year(msg):
    for k in ("published", "issued", "published-online", "published-print"):
        parts = ((msg.get(k) or {}).get("date-parts") or [[None]])[0]
        if parts and parts[0]:
            return parts[0]
    return ""


def crossref_verify(client, doi) -> dict:
    """status: crossref_verified | registered_other_agency | not_registered | not_in_crossref | invalid_doi"""
    d = normalize_doi(doi)
    rec = {"doi": d or str(doi), "valid": False, "status": "invalid_doi", "agency": "",
           "title": "", "year": "", "journal": ""}
    if not d:
        return rec
    data = client.get(f"{CROSSREF}/{quote(d, safe='/:()')}", {"mailto": client.cfg.email or None},
                      source="crossref", missing_ok=True)
    if data:
        msg = data.get("message") or {}
        rec.update(valid=True, status="crossref_verified", agency="Crossref",
                   title=(msg.get("title") or [""])[0], year=_first_year(msg),
                   journal=(msg.get("container-title") or [""])[0])
        return rec
    # Not in Crossref: ask doi.org which agency (if any) registered it.
    rec.update(valid=None, status="not_in_crossref")
    try:
        ra = client.get(f"{DOI_RA}/{quote(d, safe='/:()')}", source="doi_ra", missing_ok=True)
    except APIError:
        rec.update(valid=None, status="registration_unknown")
        return rec            # cannot infer invalidity from network failure
    entry = (ra[0] if isinstance(ra, list) and ra else ra) or {}
    if entry.get("RA"):
        rec.update(valid=True, status="registered_other_agency", agency=entry["RA"])
    elif entry.get("status"):
        rec["status"] = "not_registered"
    return rec


def unpaywall_lookup(client, doi):
    """Return (landing_page_url, pdf_url); ('', '') if not OA / unknown."""
    if not client.cfg.email:
        raise ValueError("--oa requires an email (config.ini or LITSEARCH_EMAIL)")
    d = normalize_doi(doi)
    data = client.get(f"{UNPAYWALL}/{quote(d, safe='/:()')}", {"email": client.cfg.email},
                      source="unpaywall", missing_ok=True)
    if not data or not data.get("is_oa"):
        return "", ""
    best = data.get("best_oa_location") or {}
    locations = [best] + (data.get("oa_locations") or [])
    pdf = next((x["url_for_pdf"] for x in locations if x and x.get("url_for_pdf")), "")
    landing = best.get("url_for_landing_page") or best.get("url") or ""
    return landing, pdf
```

## `scripts/acceptance_egor.py`

```python
"""Execute the real two-provider EGOR smoke test; no fabricated data."""
import json
import subprocess
import sys


def main():
    cmd = [sys.executable, '-m', 'litsearch', 'search', 'ethylene glycol oxidation',
           'nickel', 'cobalt', '--from-year', '2019', '--to-year', '2026',
           '--sources', 'both', '--limit', '30', '--require-all-sources',
           '--out', 'results/egor', '--format', 'all']
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    print(proc.stdout, end='')
    if proc.stderr:
        print(proc.stderr, file=sys.stderr, end='')
    try:
        outcome = json.loads(proc.stdout)
    except json.JSONDecodeError:
        print('FAIL: command did not produce a JSON summary', file=sys.stderr)
        return 1
    contributions = outcome.get('in_result', {})
    ok = (proc.returncode == 0 and
          contributions.get('openalex', 0) > 0 and
          contributions.get('semantic_scholar', 0) > 0)
    print('PASS: both live providers contributed' if ok else
          'FAIL: no confirmed results from both live providers', file=sys.stderr)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
```

## `tests/test_litsearch.py`

```python
import json
from pathlib import Path

import pytest

from litsearch import cli, core
from litsearch.client import APIError, Cache, Client, retry_delay
from litsearch.config import Config, valid_contact_email
from litsearch.core import Outcome, apply_oa, matches, rank
from litsearch.models import Paper, Query, abstract_from_index, merge_papers, normalize_doi
from litsearch.output import compact_record, export, truncate
from litsearch.providers import (crossref_verify, from_openalex, from_s2, openalex_search,
                                 s2_search, unpaywall_lookup)


# ---------- models ----------
def test_doi_normalization():
    assert normalize_doi("https://doi.org/10.1234/ABC.9") == "10.1234/abc.9"
    assert normalize_doi("doi.org/10.1000/XYZ") == "10.1000/xyz"
    assert normalize_doi("DOI: 10.1000/xyz.") == "10.1000/xyz"
    assert normalize_doi("10.1002/(SICI)1097-4571(199601)47:1<1::AID-X>3.0.CO;2-E").endswith("3.0.co;2-e")
    assert normalize_doi("not-a-doi") == "" and normalize_doi(None) == ""


def test_inverted_index_with_gaps_and_order():
    assert abstract_from_index({"oxide": [1], "Nickel": [0], "works": [5]}) == "Nickel oxide works"
    assert abstract_from_index(None) == ""


def test_query_phrase_quoting():
    q = Query(terms=["ethylene glycol oxidation", "nickel", "cobalt"])
    assert q.phrased == '"ethylene glycol oxidation" nickel cobalt'
    assert q.plain == "ethylene glycol oxidation nickel cobalt"
    assert Query(terms=["a b"], phrase=False).phrased == "a b"


def test_merge_by_doi_prefers_longer_abstract_and_unions():
    a = Paper(title="Nickel EG oxidation catalysts", doi="10.1000/a", citations=11, abstract="short", sources=["openalex"], score=0.5)
    b = Paper(title="x", doi="10.1000/a", citations=12, abstract="a much longer abstract", tldr="Makes formate",
              sources=["semantic_scholar"], score=0.25)
    (m,) = merge_papers([a, b])
    assert (m.citations, m.abstract, m.tldr) == (12, "a much longer abstract", "Makes formate")
    assert m.sources == ["openalex", "semantic_scholar"] and m.score == 0.75
    assert a.sources == ["openalex"]          # inputs are not mutated


def test_merge_doi_less_into_doi_by_long_title_but_not_short():
    t = "Nickel cobalt oxide for ethylene glycol electro-oxidation"
    merged = merge_papers([Paper(title=t, doi="10.1000/a", sources=["openalex"]),
                           Paper(title=t.upper(), sources=["semantic_scholar"], s2_id="s1")])
    assert len(merged) == 1 and len(merged[0].sources) == 2
    short = merge_papers([Paper(title="Introduction", s2_id="1"), Paper(title="Introduction", openalex_id="2")])
    assert len(short) == 2


# ---------- filters / ranking ----------
def test_matches_word_boundaries_wildcards_alternatives():
    p = Paper(title="Ni Co ethylene glycol oxidation", abstract="Formate production; dinickel species")
    assert matches(p, ["Ni", "formate"], ["oxygen evolution"])
    assert not matches(Paper(title="dinickel complex"), ["Ni"])          # no substring false positive
    assert matches(p, ["oxid*"]) and not matches(p, ["oxid"])
    assert matches(p, ["copper|Ni"]) and not matches(p, ["copper|silver"])
    assert not matches(p, [], ["FORMATE"])


def test_keep_no_abstract_flag():
    p = Paper(title="Catalyst study")
    assert not matches(p, ["nickel"])
    assert matches(p, ["nickel"], keep_no_abstract=True)
    assert not matches(p, ["nickel"], ["catalyst"], keep_no_abstract=True)   # excludes still apply


def test_rank_orders():
    a, b = Paper(title="a", citations=1, score=0.9), Paper(title="b", citations=50, score=0.1)
    assert rank([a, b], "relevance")[0] is a
    assert rank([a, b], "citations")[0] is b
    old, new = Paper(title="o", publication_date="2019-01-01"), Paper(title="n", publication_date="2024-02-02")
    assert rank([old, new], "date")[0] is new


# ---------- parsers ----------
def test_from_openalex():
    p = from_openalex({"display_name": "EG", "doi": "https://doi.org/10.1234/A", "publication_year": 2024,
                       "cited_by_count": 17, "abstract_inverted_index": {"Nickel": [0], "oxidation": [1]},
                       "primary_location": {"source": {"display_name": "J"}}, "is_retracted": True,
                       "best_oa_location": {"pdf_url": "https://x/p.pdf"}})
    assert (p.doi, p.abstract, p.journal, p.citations, p.retracted, p.pdf_url) == \
        ("10.1234/a", "Nickel oxidation", "J", 17, True, "https://x/p.pdf")
    assert from_openalex({"primary_location": None, "best_oa_location": None}).title == ""


def test_from_s2_tolerates_nulls():
    p = from_s2({"title": "T", "externalIds": {"DOI": "10.1234/X"}, "tldr": {"text": "S"}, "journal": None,
                 "venue": "Nature", "openAccessPdf": None})
    assert (p.doi, p.tldr, p.journal, p.pdf_url) == ("10.1234/x", "S", "Nature", "")
    assert from_s2({"tldr": None, "externalIds": None}).tldr == ""


# ---------- client ----------
class FakeResponse:
    def __init__(self, status, body=None, headers=None):
        self.status_code, self._body, self.headers = status, body, headers or {}
        self.text, self.ok = "body", status == 200

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, *responses):
        self.headers, self.responses, self.calls = {}, list(responses), []

    def get(self, url, params=None, headers=None, timeout=None):
        self.calls.append((url, params, headers))
        return self.responses.pop(0)


@pytest.fixture
def make_client(tmp_path, monkeypatch):
    monkeypatch.setattr("litsearch.client.time.sleep", lambda _: None)
    made = []

    def _make(*responses, **cfg):
        c = Config(cache_dir=str(tmp_path), s2_min_interval_seconds=0, **cfg)
        cache = Cache(tmp_path)
        made.append(cache)
        return Client(c, session=FakeSession(*responses), cache=cache)

    yield _make
    for c in made:
        c.close()


def test_retry_delay():
    assert retry_delay("3", 1) == 3 and retry_delay("bad", 2) == 2 and retry_delay(None, 7) == 7


def test_429_retried_then_cached(make_client):
    c = make_client(FakeResponse(429, headers={"Retry-After": "0"}), FakeResponse(200, {"ok": 1}))
    assert c.get("https://x/api", {"q": 1}, source="s2") == {"ok": 1}
    assert c.get("https://x/api", {"q": 1}, source="s2") == {"ok": 1}
    assert len(c.session.calls) == 2


def test_long_retry_after_fails_fast(make_client):
    c = make_client(FakeResponse(429, headers={"Retry-After": "3600"}), retry_max_seconds=5)
    with pytest.raises(APIError, match="Retry-After"):
        c.get("https://x/api", source="s2")
    assert len(c.session.calls) == 1


def test_retries_exhausted_raises_not_empty(make_client):
    c = make_client(*[FakeResponse(429)] * 4, max_retries=3)
    with pytest.raises(APIError, match="retries exhausted"):
        c.get("https://x/api", source="s2")


def test_404_negative_cached_and_auth_not_in_cache_key(make_client):
    c = make_client(FakeResponse(404))
    assert c.get("https://x/api", {"email": "a@b.org"}, source="unpaywall", missing_ok=True) is None
    assert c.get("https://x/api", {"email": "other@b.org"}, source="unpaywall", missing_ok=True) is None
    assert len(c.session.calls) == 1


def test_openalex_key_sent_as_bearer_header_not_param(make_client):
    c = make_client(FakeResponse(200, {"results": []}), openalex_api_key="K")
    c.get("https://api.openalex.org/works", {"search": "x"}, source="openalex")
    _, params, headers = c.session.calls[0]
    assert headers == {"Authorization": "Bearer K"} and "api_key" not in params


# ---------- providers ----------
def test_openalex_params_and_pagination(make_client):
    page = lambda n: FakeResponse(200, {"results": [{"display_name": f"t{i}"} for i in range(n)]})
    c = make_client(page(100), page(50))
    q = Query(terms=["ethylene glycol oxidation", "nickel"], from_year=2018, min_citations=5, kind="article", sort="citations")
    assert len(openalex_search(c, q, 150)) == 150
    _, params, _ = c.session.calls[0]
    assert params["search"] == '"ethylene glycol oxidation" nickel'
    assert params["filter"] == "from_publication_date:2018-01-01,cited_by_count:>4,type:article"
    assert params["sort"] == "cited_by_count:desc" and params["per_page"] == 100
    assert c.session.calls[1][1]["page"] == 2


def test_s2_params_year_and_type(make_client):
    c = make_client(FakeResponse(200, {"data": [{"title": "a"}]}))
    s2_search(c, Query(terms=["x"], from_year=2018, kind="review"), 10)
    params = c.session.calls[0][1]
    assert params["year"] == "2018-" and params["publicationTypes"] == "Review"


def test_s2_partial_results_when_later_page_fails(make_client):
    first = FakeResponse(200, {"data": [{"title": str(i)} for i in range(2)], "next": 2})
    c = make_client(first, *[FakeResponse(429)] * 4, max_retries=3)
    assert len(s2_search(c, Query(terms=["x"]), 4)) == 2


def test_unpaywall_and_apply_oa_keeps_existing(make_client):
    body = {"is_oa": True, "best_oa_location": {"url_for_landing_page": "https://l"},
            "oa_locations": [{"url_for_pdf": "https://p.pdf"}]}
    c = make_client(FakeResponse(200, body), FakeResponse(200, {"is_oa": False}), email="me@uni.edu")
    assert unpaywall_lookup(c, "10.1000/a") == ("https://l", "https://p.pdf")
    p = Paper(doi="10.1000/b", pdf_url="https://kept.pdf")
    apply_oa(c, [p], [])
    assert p.pdf_url == "https://kept.pdf"


def test_crossref_verify_paths(make_client):
    ok = {"message": {"title": ["T"], "issued": {"date-parts": [[None]]}, "published": {"date-parts": [[2020, 1]]},
                      "container-title": ["J"]}}
    c = make_client(FakeResponse(200, ok), FakeResponse(404), FakeResponse(200, [{"DOI": "x", "RA": "DataCite"}]),
                    FakeResponse(404), FakeResponse(200, [{"DOI": "x", "status": "DOI does not exist"}]))
    assert crossref_verify(c, "10.1000/a")["year"] == 2020
    assert crossref_verify(c, "10.5281/zenodo.1")["status"] == "registered_other_agency"
    assert crossref_verify(c, "10.9999/nope")["status"] == "not_registered"
    assert crossref_verify(c, "garbage")["status"] == "invalid_doi"


# ---------- core ----------
def _paper(title, doi, src, year=2023, cites=5, abstract="nickel cobalt ethylene glycol"):
    return Paper(title=title, doi=doi, year=year, citations=cites, abstract=abstract, sources=[src])


def test_search_fuses_sources_and_reports_counts(monkeypatch):
    monkeypatch.setattr(core, "openalex_search", lambda c, q, n: [_paper("A long title about EGOR catalysis", "10.1000/a", "openalex"),
                                                                  _paper("Only OA paper with long title here", "10.1000/b", "openalex")])
    monkeypatch.setattr(core, "s2_search", lambda c, q, n: [_paper("A long title about EGOR catalysis", "10.1000/a", "semantic_scholar"),
                                                            _paper("Old paper from long ago in time", "10.1000/c", "semantic_scholar", year=2010)])
    out = core.search(object(), Query(terms=["x"], from_year=2018), limit=10)
    assert [p.doi for p in out.papers] == ["10.1000/a", "10.1000/b"]      # fused leader first, old paper filtered
    assert out.in_result == {"openalex": 2, "semantic_scholar": 1}


def test_search_partial_failure_warns_and_total_failure_raises(monkeypatch):
    def boom(*a):
        raise APIError("semantic scholar HTTP 429 (retries exhausted)")
    monkeypatch.setattr(core, "openalex_search", lambda c, q, n: [_paper("T" * 30, "10.1000/a", "openalex")])
    monkeypatch.setattr(core, "s2_search", boom)
    out = core.search(object(), Query(terms=["x"]), limit=5)
    assert len(out.papers) == 1 and "429" in out.warnings[0] and out.fetched["semantic_scholar"] == 0
    monkeypatch.setattr(core, "openalex_search", boom)
    with pytest.raises(APIError, match="all selected providers failed"):
        core.search(object(), Query(terms=["x"]), limit=5)


def test_search_validation():
    with pytest.raises(ValueError):
        core.search(object(), Query(terms=[" "]))
    with pytest.raises(ValueError):
        core.search(object(), Query(terms=["x"], from_year=2024, to_year=2020))


def test_related_tags_relations_and_oa_does_not_wipe_links(monkeypatch):
    rec = Paper(title="R" * 30, doi="10.1000/r", pdf_url="https://kept.pdf", sources=["semantic_scholar"])
    both = Paper(title="B" * 30, doi="10.1000/b", citations=9, sources=["semantic_scholar"])
    monkeypatch.setattr(core, "s2_recommendations", lambda c, d, n: [rec, both])
    monkeypatch.setattr(core, "s2_citations", lambda c, d, n: [Paper(title="B" * 30, doi="10.1000/b", citations=9, sources=["semantic_scholar"])])
    monkeypatch.setattr(core, "unpaywall_lookup", lambda c, d: ("", ""))
    out = core.related(object(), "10.1000/seed", limit=5, oa=True)
    by = {p.doi: p for p in out.papers}
    assert by["10.1000/b"].relation == ["recommended", "citing"] and by["10.1000/r"].pdf_url == "https://kept.pdf"


def test_related_zero_citations_is_not_an_error(monkeypatch):
    monkeypatch.setattr(core, "s2_recommendations", lambda c, d, n: [])
    monkeypatch.setattr(core, "s2_citations", lambda c, d, n: [])
    monkeypatch.setattr(core, "openalex_citing", lambda c, d, n: [])
    assert core.related(object(), "10.1000/seed").papers == []


# ---------- output ----------
def test_export_csv_full_jsonl_compact_and_dotted_name(tmp_path):
    abstract = "word " * 200
    p = Paper(title="T", doi="10.1000/a", year=2023, citations=0, abstract=abstract, tldr="S",
              pdf_url="https://p.pdf", sources=["openalex"], s2_id="zz")
    files = export([p], str(tmp_path / "run.v2"), "all", abstract_chars=50)
    assert sorted(Path(f).name for f in files) == ["run.v2.csv", "run.v2.jsonl", "run.v2.md"]
    assert abstract.strip() in Path(files[0]).read_text(encoding="utf-8-sig").replace("\r", "")
    rec = json.loads(Path(files[1]).read_text(encoding="utf-8"))
    assert rec["abstract"].endswith("…") and len(rec["abstract"]) <= 51
    assert rec["citations"] == 0 and rec["oa"] == "https://p.pdf" and "s2_id" not in rec and "journal" not in rec


def test_truncate_word_boundary():
    assert truncate("alpha beta gamma", 8) == "alpha…" and truncate("short", 50) == "short"


# ---------- cli ----------
def test_cli_search_summary_and_exit_codes(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("LITSEARCH_CACHE_DIR", str(tmp_path / "c"))
    monkeypatch.setenv("LITSEARCH_CONFIG", str(tmp_path / "none.ini"))
    open(tmp_path / "none.ini", "w").close()
    out = Outcome(papers=[_paper("T" * 30, "10.1000/a", "openalex")], fetched={"openalex": 1, "semantic_scholar": 0})
    monkeypatch.setattr(cli, "search", lambda *a, **k: out)
    argv = ["search", "ethylene glycol", "nickel", "--out", str(tmp_path / "r"), "--verbose"]
    assert cli.main(argv) == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["in_result"] == {"openalex": 1, "semantic_scholar": 0} and len(summary["files"]) == 3
    assert cli.main(argv + ["--require-all-sources"]) == 3


def test_cli_oa_rejects_placeholder_email(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("LITSEARCH_CONFIG", str(tmp_path / "c.ini"))
    (tmp_path / "c.ini").write_text("[litsearch]\nemail = your.real.email@example.edu\n")
    assert cli.main(["search", "x", "--oa"]) == 2
    assert not valid_contact_email("a@example.com") and valid_contact_email("a@uni.edu")


def test_citations_request_uses_nested_fields(make_client):
    from litsearch.providers import s2_citations
    c = make_client(FakeResponse(200, {"data": [{"citingPaper": {"title": "Ni electrocatalysis"}}]}))
    papers = s2_citations(c, "10.1000/source")
    assert papers[0].title == "Ni electrocatalysis"
    fields = c.session.calls[0][1]["fields"]
    assert "citingPaper.title" in fields and "citingPaper.externalIds" in fields


def test_crossref_unknown_ra_is_inconclusive(make_client):
    c = make_client(FakeResponse(404), *[FakeResponse(429)] * 4, max_retries=3)
    record = crossref_verify(c, "10.1000/source")
    assert record["valid"] is None and record["status"] == "registration_unknown"


def test_partial_pagination_warnings_are_exposed(make_client):
    c = make_client(FakeResponse(200, {"results": [{"display_name": str(i)} for i in range(100)]}),
                    *[FakeResponse(429)] * 4, max_retries=3)
    assert len(openalex_search(c, Query(terms=["nickel"]), 101)) == 100
    assert any("partial results" in w for w in c.warnings)
```

