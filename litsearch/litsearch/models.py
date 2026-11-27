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
