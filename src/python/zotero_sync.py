#!/usr/bin/env python3
"""
zotero_sync.py — Unified Zotero Library Synchronizer & Grounding Engine.

Supports TWO operating modes:
1. LOCAL APP MODE (Zero-Auth, Recommended):
   Directly reads the desktop Zotero app database (`zotero.sqlite`).
   Requires zero API keys, zero configuration, works 100% offline.
2. CLOUD API MODE (Remote):
   Fetches metadata, notes, and annotations via Zotero Web API v3
   using ZOTERO_API_KEY and ZOTERO_LIBRARY_ID.

Auto-Detect: If a local Zotero installation is found on the machine,
it automatically uses Local Mode unless cloud credentials are explicitly provided.
"""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

# Import local Zotero extractor
try:
    from zotero_local import find_local_zotero_db, list_local_collections, sync_local_zotero
except ImportError:
    from src.python.zotero_local import find_local_zotero_db, list_local_collections, sync_local_zotero


ZOTERO_API_BASE = "https://api.zotero.org"
PAGE_REF_PATTERN = re.compile(r"\b(?:p\.|pp\.|page)\s*(\d+)", re.IGNORECASE)
NON_ALNUM_PATTERN = re.compile(r"[^a-z0-9]+")


def load_dotenv(env_path: Path = Path(".env")) -> None:
    """Lightweight .env loader so script runs cleanly without python-dotenv."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        os.environ.setdefault(key, val)


def zotero_get_json(url: str, api_key: str) -> Tuple[Any, Dict[str, str]]:
    req = urllib.request.Request(
        url,
        headers={
            "Zotero-API-Key": api_key,
            "Zotero-API-Version": "3",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode("utf-8")
            headers = {k.lower(): v for k, v in resp.headers.items()}
            return json.loads(body), headers
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Zotero API HTTP {exc.code} on {url}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error connecting to Zotero API: {exc.reason}") from exc


def fetch_paginated_items(
    base_endpoint: str,
    api_key: str,
    params: Optional[Dict[str, str]] = None,
) -> List[Dict[str, Any]]:
    all_items: List[Dict[str, Any]] = []
    start = 0
    limit = 100
    query_params = dict(params or {})
    query_params["limit"] = str(limit)

    while True:
        query_params["start"] = str(start)
        qs = urllib.parse.urlencode(query_params)
        url = f"{base_endpoint}?{qs}"
        batch, headers = zotero_get_json(url, api_key)
        if not isinstance(batch, list) or not batch:
            break

        all_items.extend(batch)
        total_results = int(headers.get("total-results", len(all_items)))
        start += len(batch)
        if start >= total_results:
            break

    return all_items


def extract_year(date_str: str) -> str:
    match = re.search(r"\b(19|20)\d{2}\b", date_str or "")
    return match.group(0) if match else "nd"


def slugify_token(text: str) -> str:
    cleaned = NON_ALNUM_PATTERN.sub("", (text or "").lower())
    return cleaned or "item"


def build_citekey(data: Dict[str, Any], used_keys: Set[str]) -> str:
    extra = data.get("extra") or ""
    for line in extra.splitlines():
        if line.lower().startswith("citation key:"):
            explicit = line.split(":", 1)[1].strip()
            if explicit and explicit not in used_keys:
                used_keys.add(explicit)
                return explicit

    creators = data.get("creators") or []
    surname = "anon"
    if creators:
        first = creators[0]
        surname = slugify_token(first.get("lastName") or first.get("name") or "anon")

    year = extract_year(data.get("date") or "")
    title = data.get("title") or "untitled"
    stopwords = {"a", "an", "the", "on", "of", "in", "for", "to", "and"}
    words = [w for w in re.findall(r"[a-zA-Z0-9]+", title.lower()) if w not in stopwords]
    first_word = slugify_token(words[0]) if words else "work"

    base_key = f"{surname}{year}{first_word}"
    candidate = base_key
    suffix_idx = 0
    while candidate in used_keys:
        suffix = chr(ord("a") + (suffix_idx % 26))
        candidate = f"{base_key}{suffix}"
        suffix_idx += 1

    used_keys.add(candidate)
    return candidate


def strip_html(raw_html: str) -> str:
    text = re.sub(r"<[^>]+>", " ", raw_html or "")
    return re.sub(r"\s+", " ", text).strip()


def format_bibtex_entry(citekey: str, data: Dict[str, Any]) -> str:
    zotero_type = data.get("itemType", "misc")
    bib_type_map = {
        "journalArticle": "article",
        "book": "book",
        "bookSection": "incollection",
        "conferencePaper": "inproceedings",
        "report": "techreport",
        "thesis": "phdthesis",
        "workingPaper": "unpublished",
    }
    bib_type = bib_type_map.get(zotero_type, "misc")

    creators = data.get("creators") or []
    author_list = []
    for c in creators:
        if c.get("creatorType") in {"author", "editor", None}:
            last = c.get("lastName", "").strip()
            first = c.get("firstName", "").strip()
            if last and first:
                author_list.append(f"{last}, {first}")
            elif last or c.get("name"):
                author_list.append(last or c["name"].strip())

    fields: List[Tuple[str, str]] = []
    if author_list:
        fields.append(("author", " and ".join(author_list)))
    if data.get("title"):
        fields.append(("title", f"{{{data['title']}}}"))
    year = extract_year(data.get("date") or "")
    if year != "nd":
        fields.append(("year", year))
    if data.get("publicationTitle"):
        fields.append(("journal", data["publicationTitle"]))
    if data.get("publisher") or data.get("institution"):
        fields.append(("publisher", data.get("publisher") or data.get("institution")))
    if data.get("volume"):
        fields.append(("volume", data["volume"]))
    if data.get("issue"):
        fields.append(("number", data["issue"]))
    if data.get("pages"):
        fields.append(("pages", data["pages"]))
    if data.get("DOI"):
        fields.append(("doi", data["DOI"]))
    if data.get("url"):
        fields.append(("url", data["url"]))

    lines = [f"@{bib_type}{{{citekey},"]
    for k, v in fields:
        safe_v = str(v).replace("\n", " ").strip()
        lines.append(f"  {k} = {{{safe_v}}},")
    lines.append("}")
    return "\n".join(lines)


def sync_cloud_library(
    api_key: str,
    library_id: str,
    library_type: str,
    collection_key: Optional[str],
    index_output: Path,
    bib_output: Path,
) -> int:
    prefix = "groups" if library_type == "group" else "users"
    base_lib_url = f"{ZOTERO_API_BASE}/{prefix}/{library_id}"

    if collection_key:
        items_url = f"{base_lib_url}/collections/{collection_key}/items"
    else:
        items_url = f"{base_lib_url}/items"

    print(f"[SYNC] Fetching items from Cloud API: {items_url} ...")
    raw_items = fetch_paginated_items(items_url, api_key)

    parents: Dict[str, Dict[str, Any]] = {}
    children_by_parent: Dict[str, List[Dict[str, Any]]] = {}

    for item in raw_items:
        data = item.get("data", {})
        item_key = data.get("key")
        item_type = data.get("itemType")
        parent_key = data.get("parentItem")

        if item_type in {"note", "annotation", "attachment"}:
            if parent_key:
                children_by_parent.setdefault(parent_key, []).append(data)
            continue

        if item_key:
            parents[item_key] = data

    used_keys: Set[str] = set()
    indexed_items: Dict[str, Any] = {}
    bib_entries: List[str] = []

    for item_key, data in sorted(parents.items(), key=lambda kv: kv[1].get("title", "")):
        citekey = build_citekey(data, used_keys)
        children = children_by_parent.get(item_key, [])

        extracted_pages: Set[int] = set()
        notes_summary: List[str] = []

        for child in children:
            ctype = child.get("itemType")
            if ctype == "annotation":
                page_label = str(child.get("annotationPageLabel") or "").strip()
                if page_label.isdigit():
                    extracted_pages.add(int(page_label))
                quote = (child.get("annotationText") or "").strip()
                comment = (child.get("annotationComment") or "").strip()
                if quote or comment:
                    notes_summary.append(f"[p.{page_label or '?'}] {quote} {comment}".strip())
            elif ctype == "note":
                plain_note = strip_html(child.get("note") or "")
                for p_match in PAGE_REF_PATTERN.finditer(plain_note):
                    extracted_pages.add(int(p_match.group(1)))
                if plain_note:
                    notes_summary.append(plain_note[:500])

        creators = [
            f"{c.get('lastName', '')}, {c.get('firstName', '')}".strip(", ")
            for c in (data.get("creators") or [])
        ]

        indexed_items[citekey] = {
            "zotero_key": item_key,
            "item_type": data.get("itemType"),
            "title": data.get("title", ""),
            "authors": creators,
            "year": extract_year(data.get("date") or ""),
            "publication": data.get("publicationTitle") or data.get("publisher") or "",
            "doi": data.get("DOI", ""),
            "tags": [t.get("tag") for t in (data.get("tags") or []) if t.get("tag")],
            "extracted_pages": sorted(extracted_pages),
            "notes_count": len(notes_summary),
            "notes_preview": notes_summary[:10],
        }

        bib_entries.append(format_bibtex_entry(citekey, data))

    payload = {
        "synced_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sync_mode": "cloud_api",
        "library_type": library_type,
        "library_id": library_id,
        "collection_key": collection_key,
        "total_items": len(indexed_items),
        "items": indexed_items,
    }

    index_output.parent.mkdir(parents=True, exist_ok=True)
    index_output.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    bib_output.parent.mkdir(parents=True, exist_ok=True)
    bib_output.write_text("\n\n".join(bib_entries) + "\n", encoding="utf-8")

    return len(indexed_items)


def main() -> None:
    load_dotenv()

    parser = argparse.ArgumentParser(
        description="Unified Zotero synchronizer: supports local desktop Zotero app (Zero-Auth) & cloud API."
    )
    parser.add_argument(
        "--mode",
        choices=["auto", "local", "cloud"],
        default="auto",
        help="Sync mode: 'local' (desktop app zotero.sqlite), 'cloud' (API v3), or 'auto' (detect).",
    )
    parser.add_argument(
        "--local-db",
        type=Path,
        help="Explicit path to local zotero.sqlite (optional).",
    )
    parser.add_argument(
        "--list-collections",
        action="store_true",
        help="List available collections (local or cloud).",
    )
    parser.add_argument(
        "--collection",
        type=str,
        default=os.environ.get("ZOTERO_COLLECTION_KEY"),
        help="Collection name or key to filter by. Syncs entire library if omitted.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Check credentials/local database without writing index files.",
    )
    parser.add_argument(
        "--index-out",
        type=Path,
        default=Path("config/zotero_collections.json"),
        help="Output path for structured JSON index.",
    )
    parser.add_argument(
        "--bib-out",
        type=Path,
        default=Path("outputs/references.bib"),
        help="Output path for generated BibTeX bibliography.",
    )
    args = parser.parse_args()

    api_key = os.environ.get("ZOTERO_API_KEY", "").strip()
    library_id = os.environ.get("ZOTERO_LIBRARY_ID", "").strip()
    library_type = os.environ.get("ZOTERO_LIBRARY_TYPE", "user").strip().lower()
    placeholders = {"your_zotero_api_key_here", "your_numeric_user_or_group_id", ""}
    has_valid_cloud_creds = bool(api_key and library_id and api_key not in placeholders and library_id not in placeholders)

    local_db = args.local_db or find_local_zotero_db()

    # Determine mode
    resolved_mode = args.mode
    if resolved_mode == "auto":
        if local_db and local_db.exists():
            resolved_mode = "local"
        elif has_valid_cloud_creds:
            resolved_mode = "cloud"
        else:
            resolved_mode = "local"  # default to checking local

    # -------------------------------------------------------------
    # 1. LOCAL APP MODE (Zero-Auth)
    # -------------------------------------------------------------
    if resolved_mode == "local":
        if not local_db or not local_db.exists():
            print(
                "[FATAL] Local Zotero database not found.\n"
                "  To use Local Mode: Install the Zotero desktop app (https://www.zotero.org/download)\n"
                "  Or configure ZOTERO_API_KEY and ZOTERO_LIBRARY_ID in .env for Cloud Mode.",
                file=sys.stderr,
            )
            sys.exit(2)

        if args.list_collections:
            colls = list_local_collections(local_db)
            print(f"\n[LOCAL] Collections in local Zotero database ({local_db}):\n")
            print(f" {'COLLECTION NAME':<35} | {'KEY':<10} | {'ITEMS'}")
            print("-" * 55)
            for c in colls:
                print(f" {c['name']:<35} | {c['key']:<10} | {c['item_count']}")
            print()
            sys.exit(0)

        if args.dry_run:
            colls = list_local_collections(local_db)
            total = sum(c["item_count"] for c in colls)
            print(f"[CHECK] ✅ Local Zotero App detected: {local_db}")
            print(f"[CHECK] {len(colls)} collections, approximately {total} items available.")
            print(f"[CHECK] Ready to sync via: make sync-zotero (or 'make zotero-local')")
            sys.exit(0)

        try:
            total = sync_local_zotero(
                db_path=local_db,
                collection_filter=args.collection,
                index_output=args.index_out,
                bib_output=args.bib_out,
            )
            print(f"[PASS] Local Zotero sync complete: {total} item(s) extracted from {local_db.name}")
            print(f"  - Metadata index: {args.index_out}")
            print(f"  - BibTeX file:    {args.bib_out}")
            sys.exit(0)
        except Exception as exc:
            print(f"[FATAL] Local Zotero sync failed: {exc}", file=sys.stderr)
            sys.exit(2)

    # -------------------------------------------------------------
    # 2. CLOUD API MODE (Remote)
    # -------------------------------------------------------------
    elif resolved_mode == "cloud":
        if not has_valid_cloud_creds:
            print(
                "[FATAL] Cloud Mode selected but ZOTERO_API_KEY or ZOTERO_LIBRARY_ID is missing.\n"
                "  1. Go to https://www.zotero.org/settings/keys\n"
                "  2. Create a private key and note your numeric User ID\n"
                "  3. Add both to your .env file\n"
                "  (Tip: If Zotero is installed on this computer, use Local Mode: 'python3 src/python/zotero_sync.py --mode local')",
                file=sys.stderr,
            )
            sys.exit(2)

        if args.dry_run:
            try:
                prefix = "groups" if library_type == "group" else "users"
                count_url = f"{ZOTERO_API_BASE}/{prefix}/{library_id}/items?limit=1"
                _, headers = zotero_get_json(count_url, api_key)
                total = int(headers.get("total-results", 0))
                print(f"[CHECK] ✅ Zotero Cloud credentials valid.")
                print(f"[CHECK] Library ID {library_id} ({library_type}) — {total} total items accessible.")
                sys.exit(0)
            except Exception as exc:
                print(f"[FAIL] Zotero Cloud credential check failed: {exc}", file=sys.stderr)
                sys.exit(1)

        try:
            total = sync_cloud_library(
                api_key=api_key,
                library_id=library_id,
                library_type=library_type,
                collection_key=args.collection,
                index_output=args.index_out,
                bib_output=args.bib_out,
            )
            print(f"[PASS] Cloud Zotero sync complete: {total} item(s) synced -> {args.index_out} & {args.bib_out}")
            sys.exit(0)
        except Exception as exc:
            print(f"[FATAL] Cloud Zotero sync failed: {exc}", file=sys.stderr)
            sys.exit(2)


if __name__ == "__main__":
    main()
