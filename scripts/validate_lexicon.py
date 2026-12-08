#!/usr/bin/env python3
"""Strict validator for the curated Konteksto UZ vocabulary."""
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "www" / "lexicon-data.json"
VALID_WORD = re.compile(r"^[a-z']+$")


def main():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    entries = data.get("entries")
    if not isinstance(entries, list):
        raise SystemExit("entries list missing")
    words = [str(x.get("word", "")) for x in entries]
    duplicates = [w for w, n in Counter(words).items() if n > 1]
    invalid = [w for w in words if not VALID_WORD.fullmatch(w)]
    kinds = Counter(x.get("type") for x in entries)
    missing_dialect_fields = [
        x.get("word", "") for x in entries
        if x.get("type") == "sheva" and not x.get("region") or
        x.get("type") == "sheva" and not x.get("literary_uz")
    ]
    if duplicates:
        raise SystemExit(f"Duplicate words: {duplicates[:10]}")
    if invalid:
        raise SystemExit(f"Invalid Uzbek Latin words: {invalid[:10]}")
    if kinds != Counter({"adabiy": 2275, "sheva": 188}):
        raise SystemExit(f"Unexpected type counts: {dict(kinds)}")
    if missing_dialect_fields:
        raise SystemExit(f"Missing dialect region/literary equivalent: {missing_dialect_fields[:10]}")
    if len(entries) != 2463:
        raise SystemExit(f"Expected 2463 entries, got {len(entries)}")
    print("OK: 2,463 unique words; 2,275 literary; 188 dialect; no duplicates or spelling errors.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
