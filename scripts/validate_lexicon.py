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

    # The first 649 entries must stay byte-for-byte aligned with the game's
    # original hand-curated RAW_LEXICON key order (including Uzbek g' forms).
    index_text = (ROOT / "www" / "index.html").read_text(encoding="utf-8")
    raw_start = index_text.find("const RAW_LEXICON = {")
    raw_end = index_text.find("\\n    };", raw_start)
    if raw_start < 0 or raw_end < 0:
        raise SystemExit("RAW_LEXICON block not found in www/index.html")
    legacy_words = re.findall(
        r'^\\s*"([^"]+)"\\s*:',
        index_text[raw_start:raw_end],
        flags=re.MULTILINE,
    )
    legacy_count = int(data.get("meta", {}).get("existing_base_count", 0))
    if legacy_count != len(legacy_words):
        raise SystemExit(
            f"Legacy word count mismatch: metadata={legacy_count}, app={len(legacy_words)}"
        )
    if words[:legacy_count] != legacy_words:
        for index, (expected, actual) in enumerate(zip(legacy_words, words[:legacy_count])):
            if expected != actual:
                raise SystemExit(
                    f"Legacy lexicon order/spelling mismatch at #{index + 1}: "
                    f"app={expected!r}, JSON={actual!r}"
                )
        raise SystemExit("Legacy lexicon and JSON order differ")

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
    print("OK: 2,463 unique words; 2,275 literary; 188 dialect; zero duplicates; legacy 649-word order matches the app.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
