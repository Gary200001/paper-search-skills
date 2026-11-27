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
