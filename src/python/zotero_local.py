#!/usr/bin/env python3
"""
zotero_local.py — Zero-Auth Local Zotero Desktop App Extractor.

Connects directly to the local Zotero SQLite database (`zotero.sqlite`) installed
on macOS, Windows, or Linux. Extracts bibliography, collections, notes, and PDF
annotations into `config/zotero_collections.json` and `outputs/references.bib`.

Key Benefits:
- Requires ZERO API keys, tokens, or Zotero account logins.
- Works 100% offline at lightning speed.
- Automatically captures user annotations and highlighted page references.
"""

import argparse
import glob
import json
import os
import re
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple


PAGE_REF_PATTERN = re.compile(r"\b(?:p\.|pp\.|page)\s*(\d+)", re.IGNORECASE)
NON_ALNUM_PATTERN = re.compile(r"[^a-z0-9]+")


def safe_file_check(p: Optional[Path]) -> bool:
    """Check if file exists and is readable without crashing on OS/sandbox permission errors."""
    if not p:
        return False
    try:
        return p.exists() and p.is_file()
    except (PermissionError, OSError):
        return False


def safe_dir_check(p: Optional[Path]) -> bool:
    """Check if directory exists without crashing on OS/sandbox permission errors."""
    if not p:
        return False
    try:
        return p.exists() and p.is_dir()
    except (PermissionError, OSError):
        return False


def find_local_zotero_db() -> Optional[Path]:
    """Auto-detect the path to zotero.sqlite across macOS, Windows, and Linux."""
    # 1. Explicit environment variable
    explicit = os.environ.get("ZOTERO_SQLITE_PATH")
    if explicit:
        p = Path(explicit).expanduser()
        if safe_file_check(p):
            return p

    home = Path.home()
    candidates = [
        # Standard default data directory
        home / "Zotero" / "zotero.sqlite",
        # macOS Application Support profiles
        home / "Library" / "Application Support" / "Zotero" / "zotero.sqlite",
        # Linux standard data
        home / ".zotero" / "zotero.sqlite",
        # Windows APPDATA candidates
        Path(os.environ.get("APPDATA", "")) / "Zotero" / "Zotero" / "zotero.sqlite" if os.name == "nt" else None,
        Path(os.environ.get("USERPROFILE", "")) / "Zotero" / "zotero.sqlite" if os.name == "nt" else None,
    ]

    for cand in candidates:
        if safe_file_check(cand):
            return cand

    # Search inside profile subdirectories
    profile_dirs = [
        home / "Library" / "Application Support" / "Zotero" / "Profiles",
        home / ".zotero" / "zotero",
        Path(os.environ.get("APPDATA", "")) / "Zotero" / "Zotero" / "Profiles" if os.name == "nt" else None,
    ]

    for pdir in profile_dirs:
        if safe_dir_check(pdir):
            try:
                for found in pdir.glob("**/zotero.sqlite"):
                    if safe_file_check(found):
                        return found
            except (PermissionError, OSError):
                continue

    return None


def extract_year(date_str: str) -> str:
    match = re.search(r"\b(19|20)\d{2}\b", date_str or "")
    return match.group(0) if match else "nd"


def slugify_token(text: str) -> str:
    cleaned = NON_ALNUM_PATTERN.sub("", (text or "").lower())
    return cleaned or "item"


def build_citekey(first_author: str, year: str, title: str, extra: str, used_keys: Set[str]) -> str:
    """Generate BetterBibTeX-style citekey: <firstauthor><year><firstword>."""
    for line in (extra or "").splitlines():
        if line.lower().startswith("citation key:"):
            explicit = line.split(":", 1)[1].strip()
            if explicit and explicit not in used_keys:
                used_keys.add(explicit)
                return explicit

    surname = slugify_token(first_author or "anon")
    yr = extract_year(year)

    stopwords = {"a", "an", "the", "on", "of", "in", "for", "to", "and", "with", "by"}
    words = [w for w in re.findall(r"[a-zA-Z0-9]+", (title or "untitled").lower()) if w not in stopwords]
    first_word = slugify_token(words[0]) if words else "work"

    base_key = f"{surname}{yr}{first_word}"
    candidate = base_key
    suffix_idx = 0
    while candidate in used_keys:
        suffix = chr(ord("a") + (suffix_idx % 26))
        candidate = f"{base_key}{suffix}"
        suffix_idx += 1

    used_keys.add(candidate)
    return candidate


def format_bibtex_entry(citekey: str, item_type: str, fields: Dict[str, str], authors: List[str]) -> str:
    bib_type_map = {
        "journalArticle": "article",
        "book": "book",
        "bookSection": "incollection",
        "conferencePaper": "inproceedings",
        "report": "techreport",
        "thesis": "phdthesis",
        "webpage": "misc",
    }
    btype = bib_type_map.get(item_type, "misc")

    field_lines = []
    if authors:
        field_lines.append(f"  author = {{{' and '.join(authors)}}},")
    if fields.get("title"):
        field_lines.append(f"  title = {{{{{fields['title']}}}}},")
    yr = extract_year(fields.get("date", ""))
    if yr != "nd":
        field_lines.append(f"  year = {{{yr}}},")
    if fields.get("publicationTitle"):
        field_lines.append(f"  journal = {{{fields['publicationTitle']}}},")
    if fields.get("publisher"):
        field_lines.append(f"  publisher = {{{fields['publisher']}}},")
    if fields.get("volume"):
        field_lines.append(f"  volume = {{{fields['volume']}}},")
    if fields.get("issue"):
        field_lines.append(f"  number = {{{fields['issue']}}},")
    if fields.get("pages"):
        field_lines.append(f"  pages = {{{fields['pages']}}},")
    if fields.get("DOI"):
        field_lines.append(f"  doi = {{{fields['DOI']}}},")
    if fields.get("url"):
        field_lines.append(f"  url = {{{fields['url']}}},")

    return f"@{btype}{{{citekey},\n" + "\n".join(field_lines) + "\n}"


def list_local_collections(db_path: Path) -> List[Dict[str, Any]]:
    """Return all collections with item counts from local SQLite database."""
    uri = f"file:{db_path.resolve()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    cur = conn.cursor()

    cur.execute("""
        SELECT c.collectionID, c.collectionName, c.key, count(ci.itemID)
        FROM collections c
        LEFT JOIN collectionItems ci ON c.collectionID = ci.collectionID
        GROUP BY c.collectionID
        ORDER BY c.collectionName COLLATE NOCASE
    """)
    rows = cur.fetchall()
    conn.close()

    return [
        {
            "collection_id": r[0],
            "name": r[1],
            "key": r[2],
            "item_count": r[3],
        }
        for r in rows
    ]


def sync_local_zotero(
    db_path: Path,
    collection_filter: Optional[str] = None,
    index_output: Path = Path("config/zotero_collections.json"),
    bib_output: Path = Path("outputs/references.bib"),
) -> int:
    """Extract local Zotero library items and annotations into JSON index and BibTeX."""
    uri = f"file:{db_path.resolve()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    cur = conn.cursor()

    # Determine collection filter if provided (match by name or key)
    target_collection_id = None
    target_collection_name = None
    if collection_filter:
        colls = list_local_collections(db_path)
        for c in colls:
            if c["key"].lower() == collection_filter.lower() or c["name"].lower() == collection_filter.lower():
                target_collection_id = c["collection_id"]
                target_collection_name = c["name"]
                break
        if not target_collection_id:
            conn.close()
            raise ValueError(f"Collection '{collection_filter}' not found in local Zotero database.")
        print(f"[LOCAL] Filtering by collection: '{target_collection_name}' (ID: {target_collection_id})")

    # Fetch regular items (excluding notes/attachments/annotations)
    query = """
        SELECT i.itemID, i.key, it.typeName
        FROM items i
        JOIN itemTypes it ON i.itemTypeID = it.itemTypeID
        WHERE it.typeName NOT IN ('note', 'attachment', 'annotation')
    """
    params = []
    if target_collection_id is not None:
        query += " AND i.itemID IN (SELECT itemID FROM collectionItems WHERE collectionID = ?)"
        params.append(target_collection_id)

    cur.execute(query, params)
    items_raw = cur.fetchall()

    used_keys: Set[str] = set()
    indexed_items: Dict[str, Any] = {}
    bib_entries: List[str] = []

    for item_id, item_key, item_type in items_raw:
        # Fetch item fields
        cur.execute("""
            SELECT f.fieldName, v.value
            FROM itemData id
            JOIN fields f ON id.fieldID = f.fieldID
            JOIN itemDataValues v ON id.valueID = v.valueID
            WHERE id.itemID = ?
        """, (item_id,))
        fields = dict(cur.fetchall())

        # Fetch creators/authors in order
        cur.execute("""
            SELECT c.firstName, c.lastName, c.fieldMode, ct.creatorType
            FROM itemCreators ic
            JOIN creators c ON ic.creatorID = c.creatorID
            JOIN creatorTypes ct ON ic.creatorTypeID = ct.creatorTypeID
            WHERE ic.itemID = ?
            ORDER BY ic.orderIndex
        """, (item_id,))
        creators_raw = cur.fetchall()

        authors = []
        first_author_surname = "anon"
        for idx, (first, last, field_mode, ctype) in enumerate(creators_raw):
            if field_mode == 1:
                full_author = last or "Anon"
            else:
                full_author = f"{last}, {first}".strip(", ") if (last or first) else "Anon"
            authors.append(full_author)
            if idx == 0:
                first_author_surname = last or "anon"

        # Fetch child annotations (highlights, page labels, comments)
        extracted_pages: Set[int] = set()
        notes_summary: List[str] = []

        cur.execute("""
            SELECT pageLabel, text, comment
            FROM itemAnnotations
            WHERE parentItemID IN (
                SELECT itemID FROM itemAttachments WHERE parentItemID = ?
            )
        """, (item_id,))
        for page_label, text, comment in cur.fetchall():
            if page_label and str(page_label).isdigit():
                extracted_pages.add(int(page_label))
            q = (text or "").strip()
            c = (comment or "").strip()
            if q or c:
                notes_summary.append(f"[p.{page_label or '?'}] {q} {c}".strip()[:300])

        # Fetch child notes
        cur.execute("""
            SELECT note
            FROM itemNotes
            WHERE parentItemID = ?
        """, (item_id,))
        for (raw_note,) in cur.fetchall():
            clean_n = re.sub(r"<[^>]+>", " ", raw_note or "")
            for p_match in PAGE_REF_PATTERN.finditer(clean_n):
                extracted_pages.add(int(p_match.group(1)))
            if clean_n.strip():
                notes_summary.append(clean_n.strip()[:300])

        citekey = build_citekey(
            first_author=first_author_surname,
            year=fields.get("date", ""),
            title=fields.get("title", ""),
            extra=fields.get("extra", ""),
            used_keys=used_keys,
        )

        indexed_items[citekey] = {
            "zotero_key": item_key,
            "item_type": item_type,
            "title": fields.get("title", ""),
            "authors": authors,
            "year": extract_year(fields.get("date", "")),
            "publication": fields.get("publicationTitle") or fields.get("publisher") or "",
            "doi": fields.get("DOI", ""),
            "url": fields.get("url", ""),
            "extracted_pages": sorted(extracted_pages),
            "notes_count": len(notes_summary),
            "notes_preview": notes_summary[:10],
        }

        bib_entries.append(format_bibtex_entry(citekey, item_type, fields, authors))

    conn.close()

    payload = {
        "synced_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sync_mode": "local_sqlite",
        "database_path": str(db_path.resolve()),
        "collection_filter": target_collection_name or collection_filter,
        "total_items": len(indexed_items),
        "items": indexed_items,
    }

    index_output.parent.mkdir(parents=True, exist_ok=True)
    index_output.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    bib_output.parent.mkdir(parents=True, exist_ok=True)
    bib_output.write_text("\n\n".join(bib_entries) + "\n", encoding="utf-8")

    return len(indexed_items)


def main() -> None:
    parser = argparse.ArgumentParser(description="Zero-Auth Local Zotero App Extractor.")
    parser.add_argument("--db", type=Path, help="Explicit path to zotero.sqlite.")
    parser.add_argument("--list-collections", action="store_true", help="List all local collections and item counts.")
    parser.add_argument("--collection", type=str, help="Collection name or key to filter by.")
    parser.add_argument("--index-out", type=Path, default=Path("config/zotero_collections.json"))
    parser.add_argument("--bib-out", type=Path, default=Path("outputs/references.bib"))
    args = parser.parse_args()

    db_path = args.db or find_local_zotero_db()
    if not db_path:
        print("[FATAL] Could not find local Zotero database (zotero.sqlite).", file=sys.stderr)
        print("  Ensure Zotero is installed or set ZOTERO_SQLITE_PATH in .env.", file=sys.stderr)
        sys.exit(2)

    if args.list_collections:
        colls = list_local_collections(db_path)
        print(f"\nFound {len(colls)} collections in local Zotero database ({db_path}):\n")
        print(f" {'COLLECTION NAME':<35} | {'KEY':<10} | {'ITEMS'}")
        print("-" * 55)
        for c in colls:
            print(f" {c['name']:<35} | {c['key']:<10} | {c['item_count']}")
        print()
        sys.exit(0)

    try:
        count = sync_local_zotero(
            db_path=db_path,
            collection_filter=args.collection,
            index_output=args.index_out,
            bib_output=args.bib_out,
        )
        print(f"[PASS] Local Zotero sync complete: {count} item(s) extracted from {db_path.name}")
        print(f"  - Metadata index: {args.index_out}")
        print(f"  - BibTeX file:    {args.bib_out}")
        sys.exit(0)
    except Exception as exc:
        print(f"[FATAL] Local Zotero sync failed: {exc}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
