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
