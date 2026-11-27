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
    first = FakeResponse(200, {"data": [{"title": str(i)} for i in range(2)], "next": 3})
    c = make_client(first, *[FakeResponse(429)] * 4, max_retries=3)
    assert len(s2_search(c, Query(terms=["x"]), 4)) == 2
    assert [params["offset"] for _, params, _ in c.session.calls] == [0, 3, 3, 3, 3]
    assert any("partial results" in warning for warning in c.warnings)


def test_s2_uses_bulk_after_relevance_retries_are_exhausted(make_client):
    c = make_client(FakeResponse(429), FakeResponse(429),
                    FakeResponse(200, {"data": [{"title": "first"}], "token": "next"}),
                    FakeResponse(200, {"data": [{"title": "second"}]}), max_retries=1)
    q = Query(terms=["ethylene glycol oxidation", "nickel", "cobalt"], from_year=2018)
    assert [paper.title for paper in s2_search(c, q, 2)] == ["first", "second"]
    first, retry, bulk, next_page = c.session.calls
    assert first == retry
    assert bulk[0] == first[0] + "/bulk"
    assert bulk[1]["query"] == '"ethylene glycol oxidation" nickel cobalt'
    assert bulk[1]["year"] == "2018-"
    assert "tldr" not in bulk[1]["fields"].split(",")
    assert next_page[1]["token"] == "next"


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
