#!/usr/bin/env python3
"""
literature_search.py — Topic-Based Academic Paper Search, Fetcher, and Downloader.

Queries the OpenAlex open academic database (>250M scientific works) to:
1. Search papers by research topic, research question, or keywords.
2. Extract full metadata: Title, Authors, Year, Journal/Venue, DOI, Citation Count, and Abstract.
3. Automatically download Open Access (OA) PDFs directly into data/literature/.
4. Generate standard BibTeX citations and append them to outputs/references.bib.
5. Export structured search results into config/literature_search_results.json for agent context.
"""

import argparse
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

OPENALEX_WORKS_API = "https://api.openalex.org/works"
USER_AGENT = "VeriFlow/1.0 (mailto:veriflow@local.dev)"
CACHE_DIR = Path(".cache/openalex")


def reconstruct_abstract(inverted_index: Optional[Dict[str, List[int]]]) -> str:
    """Reconstruct continuous text abstract from OpenAlex inverted index representation."""
    if not inverted_index:
        return ""
    pos_words: List[Tuple[int, str]] = []
    for word, positions in inverted_index.items():
        for pos in positions:
            pos_words.append((pos, word))
    pos_words.sort(key=lambda x: x[0])
    return " ".join(word for _, word in pos_words)


def sanitize_filename(text: str, max_length: int = 50) -> str:
    """Sanitize string for filesystem paths."""
    clean = re.sub(r"[^\w\s-]", "", text).strip()
    clean = re.sub(r"[-\s]+", "_", clean)
    return clean[:max_length]


def generate_bibtex_key(author: str, year: Any, title: str) -> str:
    """Generate a clean BibTeX citation key, e.g., Card1994Minimum."""
    clean_author = re.sub(r"\W+", "", author.split()[-1] if author else "Unknown")
    year_str = str(year) if year else "nodate"
    first_words = "".join(re.sub(r"\W+", "", w).capitalize() for w in title.split()[:2])
    return f"{clean_author}{year_str}{first_words}"


def format_bibtex_entry(paper: Dict[str, Any]) -> str:
    """Generate standard BibTeX entry string for a paper."""
    key = paper["bibtex_key"]
    authors_str = " and ".join(paper["authors"]) if paper["authors"] else "Unknown"
    title_str = paper["title"].replace("{", "").replace("}", "")
    year_str = str(paper.get("year", ""))
    doi_str = paper.get("doi", "") or ""
    venue_str = paper.get("venue", "") or ""

    entry = [
        f"@article{{{key},",
        f"  title     = {{{{{title_str}}}}},",
        f"  author    = {{{authors_str}}},",
        f"  year      = {{{year_str}}},",
    ]
    if venue_str:
        entry.append(f"  journal   = {{{venue_str}}},")
    if doi_str:
        clean_doi = doi_str.replace("https://doi.org/", "")
        entry.append(f"  doi       = {{{clean_doi}}},")
    if paper.get("pdf_url"):
        entry.append(f"  url       = {{{paper['pdf_url']}}},")
    entry.append("}\n")
    return "\n".join(entry)


def search_openalex(
    query: str,
    limit: int = 10,
    year_min: Optional[int] = None,
    oa_only: bool = True,
) -> List[Dict[str, Any]]:
    """Query OpenAlex REST API for works matching the topic query."""
    params: Dict[str, Any] = {
        "search": query,
        "per-page": limit,
        "sort": "relevance_score:desc",
    }
    filters = []
    if oa_only:
        filters.append("is_oa:true")
    if year_min:
        filters.append(f"from_publication_date:{year_min}-01-01")

    if filters:
        params["filter"] = ",".join(filters)

    url = f"{OPENALEX_WORKS_API}?{urllib.parse.urlencode(params)}"
    
    # ── Local Caching ─────────────────────────────────────────────────────────
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    import hashlib
    cache_key = hashlib.sha256(url.encode("utf-8")).hexdigest()
    cache_file = CACHE_DIR / f"{cache_key}.json"

    if cache_file.exists():
        try:
            return json.loads(cache_file.read_text(encoding="utf-8"))
        except Exception:
            pass

    # ── Rate limiting throttle ────────────────────────────────────────────────
    time.sleep(1.0)

    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"[FAIL] OpenAlex API request failed: {e}", file=sys.stderr)
        return []

    results = []
    for item in data.get("results", []):
        title = item.get("title") or "Untitled Document"
        year = item.get("publication_year")

        authors = []
        for authorship in item.get("authorships", []):
            author_name = authorship.get("author", {}).get("display_name")
            if author_name:
                authors.append(author_name)

        venue = item.get("primary_location", {}).get("source", {}).get("display_name") or ""
        doi = item.get("doi") or ""
        citations = item.get("cited_by_count", 0)

        # Open access & PDF links
        oa_info = item.get("open_access", {})
        is_oa = oa_info.get("is_oa", False)
        oa_url = oa_info.get("oa_url")
        best_oa = item.get("best_oa_location") or {}
        pdf_url = best_oa.get("pdf_url") or (oa_url if (oa_url and oa_url.endswith(".pdf")) else None)

        abstract = reconstruct_abstract(item.get("abstract_inverted_index"))
        first_author = authors[0] if authors else "Unknown"
        bib_key = generate_bibtex_key(first_author, year, title)

        results.append({
            "id": item.get("id"),
            "bibtex_key": bib_key,
            "title": title,
            "authors": authors,
            "first_author": first_author,
            "year": year,
            "venue": venue,
            "doi": doi,
            "citations": citations,
            "is_oa": is_oa,
            "pdf_url": pdf_url,
            "oa_url": oa_url,
            "abstract": abstract,
            "downloaded_path": None,
        })

    return results


def download_paper_pdf(paper: Dict[str, Any], download_dir: Path) -> Optional[Path]:
    """Attempt to download open-access PDF for a paper."""
    url = paper.get("pdf_url") or paper.get("oa_url")
    if not url or not url.startswith("http"):
        return None

    download_dir.mkdir(parents=True, exist_ok=True)
    author_tag = sanitize_filename(paper["first_author"], 20)
    year_tag = str(paper.get("year", "nodate"))
    title_tag = sanitize_filename(paper["title"], 30)
    filename = f"{author_tag}_{year_tag}_{title_tag}.pdf"
    target_path = download_dir / filename

    if target_path.exists():
        return target_path

    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=25) as resp:
            content_type = resp.headers.get("Content-Type", "")
            # Check if likely PDF
            data = resp.read()
            if len(data) > 5000 and (data[:4] == b"%PDF" or "pdf" in content_type.lower() or target_path.suffix == ".pdf"):
                target_path.write_bytes(data)
                return target_path
    except Exception:
        return None

    return None


def append_to_bibtex(papers: List[Dict[str, Any]], bib_path: Path) -> int:
    """Append new papers to the project BibTeX file, avoiding duplicate keys."""
    bib_path.parent.mkdir(parents=True, exist_ok=True)
    existing_text = bib_path.read_text(encoding="utf-8") if bib_path.exists() else ""
    existing_keys = set(re.findall(r"@\w+\s*{\s*([^,\s]+)", existing_text))

    added = 0
    new_entries = []
    for p in papers:
        if p["bibtex_key"] not in existing_keys:
            new_entries.append(format_bibtex_entry(p))
            existing_keys.add(p["bibtex_key"])
            added += 1

    if new_entries:
        with bib_path.open("a", encoding="utf-8") as f:
            f.write("\n" + "\n".join(new_entries))

    return added


def main() -> None:
    parser = argparse.ArgumentParser(description="Search, fetch, and download academic literature by topic.")
    parser.add_argument("query", nargs="?", help="Research topic or search keywords (e.g. 'union wage premium fixed effects')")
    parser.add_argument("--query", dest="query_opt", help="Alternative flag for query")
    parser.add_argument("--limit", type=int, default=5, help="Maximum number of papers to fetch (default: 5)")
    parser.add_argument("--year-min", type=int, default=None, help="Earliest publication year filter (e.g. 2015)")
    parser.add_argument("--all-access", action="store_true", help="Include paywalled papers (default: Open Access only)")
    parser.add_argument("--download-pdf", action="store_true", help="Download available Open Access PDFs to data/literature/")
    parser.add_argument("--save-bib", default="outputs/references.bib", help="Path to append BibTeX entries (default: outputs/references.bib)")
    parser.add_argument("--save-json", default="config/literature_search_results.json", help="Path to save search metadata JSON")
    parser.add_argument("--output-dir", default="data/literature", help="Directory for downloaded PDFs (default: data/literature)")
    args = parser.parse_args()

    query = args.query or args.query_opt
    if not query:
        print("[ERROR] Please provide a search query. Example:\n  python3 src/python/literature_search.py 'union wage premium'", file=sys.stderr)
        sys.exit(1)

    print(f"\n[SEARCH] Searching OpenAlex academic library for: '{query}'...")
    papers = search_openalex(
        query=query,
        limit=args.limit,
        year_min=args.year_min,
        oa_only=not args.all_access,
    )

    if not papers:
        print(f"[SEARCH] No results found or network unavailable. Query: '{query}'")
        sys.exit(0)

    print(f"[SEARCH] Found {len(papers)} relevant academic works.\n")

    download_dir = Path(args.output_dir)
    downloaded_count = 0

    if args.download_pdf:
        print(f"[DOWNLOAD] Downloading open-access PDFs into {download_dir}/...")
        for p in papers:
            if p.get("pdf_url") or p.get("oa_url"):
                pdf_file = download_paper_pdf(p, download_dir)
                if pdf_file:
                    p["downloaded_path"] = str(pdf_file)
                    downloaded_count += 1

    # Print summary table
    print("=" * 90)
    print(f" {'#':<3} | {'YEAR':<5} | {'CITES':<6} | {'FIRST AUTHOR':<18} | {'TITLE':<48}")
    print("-" * 90)
    for idx, p in enumerate(papers, start=1):
        author_disp = (p["first_author"][:16] + "..") if len(p["first_author"]) > 18 else p["first_author"]
        title_disp = (p["title"][:45] + "..") if len(p["title"]) > 48 else p["title"]
        year_disp = str(p["year"] or "—")
        cites_disp = f"{p['citations']:,}"
        print(f" {idx:<3} | {year_disp:<5} | {cites_disp:<6} | {author_disp:<18} | {title_disp:<48}")
        if p.get("downloaded_path"):
            print(f"       ↳ 📄 PDF: {p['downloaded_path']}")
        elif p.get("pdf_url"):
            print(f"       ↳ 🔗 OA Link: {p['pdf_url']}")
    print("=" * 90)

    # Save JSON metadata
    if args.save_json:
        json_path = Path(args.save_json)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "query": query,
            "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "total_found": len(papers),
            "downloaded_pdfs": downloaded_count,
            "papers": papers,
        }
        with json_path.open("w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        print(f"\n[SAVE] Search metadata & abstracts saved -> {json_path}")

    # Append to BibTeX
    if args.save_bib:
        bib_path = Path(args.save_bib)
        added = append_to_bibtex(papers, bib_path)
        print(f"[BIBTEX] Appended {added} new citation(s) -> {bib_path}")

    if args.download_pdf:
        print(f"[PDFS]   Successfully downloaded {downloaded_count} paper PDF(s) into {download_dir}/\n")


if __name__ == "__main__":
    main()
