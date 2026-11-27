"""Adapters: OpenAlex, Semantic Scholar, Crossref (+doi.org RA lookup), Unpaywall."""
import logging
from urllib.parse import quote

from .client import APIError, RateLimitRetriesExhausted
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
S2_BULK_FIELDS = S2_FIELDS.replace("tldr,", "")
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
        except APIError as exc:
            if out:
                warning = f"Semantic Scholar offset {offset} failed; returning {len(out)} partial results"
                log.warning(warning)
                client.warnings.append(warning)
                break
            if isinstance(exc, RateLimitRetriesExhausted):
                client.warnings.append("Semantic Scholar relevance search returned HTTP 429 after retries. "
                                       "Trying bulk search ordered by citation count.")
                return _s2_bulk_search(client, q, limit, params)
            raise
        batch = data.get("data") or []
        out.extend(from_s2(o) for o in batch)
        next_offset = data.get("next")
        if next_offset is None or next_offset <= offset:
            break
        offset = next_offset
    return out[:limit]


def _s2_bulk_search(client, q, limit, search_params):
    params = {key: search_params[key] for key in ("year", "minCitationCount", "publicationTypes")}
    params.update(query=q.phrased, fields=S2_BULK_FIELDS, sort="citationCount:desc")
    out, token = [], None
    while len(out) < limit:
        data = client.get(f"{S2}/paper/search/bulk", {**params, "token": token}, source="s2",
                          ttl_hours=client.cfg.search_ttl_hours)
        batch = data.get("data") or []
        out.extend(from_s2(obj) for obj in batch)
        next_token = data.get("token")
        if not batch or not next_token or next_token == token:
            break
        token = next_token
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
