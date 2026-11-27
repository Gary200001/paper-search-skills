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
