#!/usr/bin/env python3
"""Uzbek Lexicon Collector (stdlib only).

Collects Uzbek word forms from Hunspell, GitHub lists, Wikimedia and the
Maqsudjonpolatov/uz-lexicon-skeleton frequency lexicon. Normalizes modern
2026 Uzbek Latin letters to the ASCII spelling used by Konteksto UZ.

Default Hugging Face mode stops after 100,000 accepted words; set --hf-limit 0
for the full 4.89M-row unigrams file. High-confidence output STRICTLY requires
at least two distinct source datasets (not merely a high frequency count).
"""

from __future__ import annotations

import argparse
import bz2
import csv
import gzip
import io
import json
import re
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path
from typing import TextIO

USER_AGENT = "KontekstoUZ-LexiconCollector/2.0 (stdlib; contact: project maintainer)"
HF_UNIGRAMS_URL = (
    "https://huggingface.co/datasets/Maqsudjonpolatov/uz-lexicon-skeleton/"
    "resolve/main/unigrams.tsv?download=true"
)
HF_ATTRIBUTION = (
    "Maqsudjon Polatov, Uzbek frequency lexicon with skeleton index (CC BY 4.0); "
    "derived from tahrirchi/uz-books-v2 (MIT) and tahrirchi/uz-crawl (Apache-2.0)."
)

DEFAULT_SOURCES = {
    "hunspell": [
        "https://raw.githubusercontent.com/u2b3k/uz-hunspell/master/uz_UZ.dic",
        "https://raw.githubusercontent.com/LibreOffice/dictionaries/master/uz_UZ/uz_UZ.dic",
        "https://raw.githubusercontent.com/wooorm/dictionaries/main/dictionaries/uz/index.dic",
    ],
    "github": [
        "https://raw.githubusercontent.com/hermitdave/FrequencyWords/master/content/2018/uz/uz_full.txt",
        "https://raw.githubusercontent.com/hermitdave/FrequencyWords/master/content/2018/uz/uz_50k.txt",
        "https://raw.githubusercontent.com/bahriddin/uzbek-words/master/words.txt",
        "https://raw.githubusercontent.com/kaharjan/uzb-frequent-words/master/frequent_words_list.txt",
    ],
    "uzwiki_titles": [
        "https://dumps.wikimedia.org/uzwiki/latest/uzwiki-latest-all-titles-in-ns0.gz",
    ],
    "uzwiktionary_titles": [
        "https://dumps.wikimedia.org/uzwiktionary/latest/uzwiktionary-latest-all-titles-in-ns0.gz",
    ],
    "uzwiki_full": [
        "https://dumps.wikimedia.org/uzwiki/latest/uzwiki-latest-pages-articles.xml.bz2",
    ],
    "uzwiktionary_full": [
        "https://dumps.wikimedia.org/uzwiktionary/latest/uzwiktionary-latest-pages-articles.xml.bz2",
    ],
}

CYR_TO_LAT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d",
    "е": "e", "ё": "yo", "ж": "j", "з": "z", "и": "i",
    "й": "y", "к": "k", "л": "l", "м": "m", "н": "n",
    "о": "o", "п": "p", "р": "r", "с": "s", "т": "t",
    "у": "u", "ф": "f", "х": "x", "ц": "ts", "ч": "ch",
    "ш": "sh", "ъ": "'", "ь": "", "э": "e", "ю": "yu",
    "я": "ya", "ў": "o'", "қ": "q", "ғ": "g'", "ҳ": "h",
}

# 2026 orthography used by the large frequency lexicon -> legacy ASCII Uzbek.
NEW_LATIN_TRANSLATION = str.maketrans({"ş": "sh", "ç": "ch", "ö": "o'", "ğ": "g'"})
APOSTROPHE_VARIANTS = re.compile(r"[‘’`ʼ´ʻˈ׳′ʻ＇]")
VALID_UZ_WORD = re.compile(r"^[a-z']+$")
CONSECUTIVE_APOSTROPHES = re.compile(r"'{2,}")
HAS_CYRILLIC = re.compile(r"[а-яёўқғҳ]", re.IGNORECASE)
TOKEN_SPLIT = re.compile(r"[^a-zA-Zа-яА-ЯёЁўЎқҚғҒҳҲşŞçÇöÖğĞ'‘’`ʼʻ]+")


def cyrillic_to_latin(text: str) -> str:
    """Convert common Uzbek Cyrillic letters to legacy Uzbek Latin."""
    s = text.lower()
    vowels = set("аеёиоуэюяў")
    out: list[str] = []
    for i, ch in enumerate(s):
        if ch == "е" and (i == 0 or s[i - 1] in vowels or s[i - 1] in ("ъ", "ь")):
            out.append("ye")
        else:
            out.append(CYR_TO_LAT.get(ch, ch))
    return "".join(out)


def normalize_uzbek_word(raw: str, min_len: int = 2, max_len: int = 28) -> str | None:
    """Return a normalized ASCII Uzbek token, or None for invalid/noisy tokens."""
    if not raw:
        return None
    word = raw.strip().lower()
    if not word:
        return None

    # Hunspell entries may end with morphology flags, e.g. word/ABCD.
    if "/" in word:
        word = word.split("/", 1)[0]

    # Translate 2026 Uzbek Latin letters first, then apostrophe variants.
    word = word.translate(NEW_LATIN_TRANSLATION)
    word = APOSTROPHE_VARIANTS.sub("'", word)

    if HAS_CYRILLIC.search(word):
        word = cyrillic_to_latin(word)

    word = CONSECUTIVE_APOSTROPHES.sub("'", word).strip("'")
    if not (min_len <= len(word) <= max_len):
        return None
    if not VALID_UZ_WORD.fullmatch(word):
        return None
    if "w" in word:
        return None
    if "c" in word and "c" in word.replace("ch", ""):
        return None
    if not any(v in word for v in "aeiou"):
        return None
    if re.search(r"(.)\1\1", word):
        return None
    return word


def source_id(url: str, kind: str) -> str:
    """Use dataset/repository identity so mirrored files do not count twice."""
    match = re.search(r"raw\.githubusercontent\.com/([^/]+/[^/]+)/", url)
    if match:
        repo = match.group(1).lower()
        if repo == "hermitdave/frequencywords":
            return "github:hermitdave/frequencywords"
        return f"{kind}:{repo}"
    return f"{kind}:{url.split('/')[2].lower()}"


def open_url(url: str, timeout: int = 60):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(request, timeout=timeout)


def load_existing_words(path: Path | None) -> set[str]:
    existing: set[str] = set()
    if not path or not path.exists():
        return existing
    text = path.read_text(encoding="utf-8-sig", errors="ignore")
    suffix = path.suffix.lower()
    if suffix == ".json":
        data = json.loads(text)
        items = data.get("entries", data) if isinstance(data, dict) else data
        if isinstance(items, list):
            for item in items:
                raw = item.get("word", "") if isinstance(item, dict) else str(item)
                token = normalize_uzbek_word(raw)
                if token:
                    existing.add(token)
    elif suffix == ".csv":
        for row in csv.DictReader(io.StringIO(text)):
            raw = row.get("word") or row.get("soz") or ""
            token = normalize_uzbek_word(raw)
            if token:
                existing.add(token)
    else:
        for line in text.splitlines():
            parts = line.strip().split()
            token = normalize_uzbek_word(parts[0] if parts else "")
            if token:
                existing.add(token)
    return existing


def collect_hunspell(urls: list[str], counts: Counter, sources: dict[str, set[str]]) -> None:
    print("[1/6] Hunspell lug'atlari...")
    for url in urls:
        tag = source_id(url, "hunspell")
        try:
            added = 0
            with open_url(url) as response:
                for index, raw_line in enumerate(io.TextIOWrapper(response, encoding="utf-8", errors="ignore")):
                    line = raw_line.strip()
                    if index == 0 and line.isdigit():
                        continue
                    word = normalize_uzbek_word(line)
                    if word:
                        counts[word] += 5
                        sources[word].add(tag)
                        added += 1
            print(f"  [+] {tag}: {added:,}")
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
            print(f"  [!] {url}: {exc}")


def collect_github_lists(urls: list[str], counts: Counter, sources: dict[str, set[str]]) -> None:
    print("[2/6] GitHub wordlistlar...")
    for url in urls:
        tag = source_id(url, "github")
        try:
            added = 0
            with open_url(url) as response:
                for raw_line in io.TextIOWrapper(response, encoding="utf-8", errors="ignore"):
                    parts = raw_line.strip().split()
                    if not parts:
                        continue
                    word = normalize_uzbek_word(parts[0])
                    if not word:
                        continue
                    frequency = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 1
                    counts[word] += max(1, min(frequency, 100_000_000))
                    sources[word].add(tag)
                    added += 1
            print(f"  [+] {tag}: {added:,}")
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
            print(f"  [!] {url}: {exc}")


def collect_huggingface_unigrams(
    url: str, counts: Counter, sources: dict[str, set[str]], limit: int, min_count: int
) -> int:
    """Stream the frequency-sorted TSV; stop at --hf-limit to avoid full download."""
    tag = "huggingface:Maqsudjonpolatov/uz-lexicon-skeleton"
    print(f"[3/6] Hugging Face unigrams (limit={limit or 'barchasi'}, min_count={min_count})...")
    added = 0
    try:
        with open_url(url, timeout=180) as response:
            stream: TextIO = io.TextIOWrapper(response, encoding="utf-8", errors="ignore")
            header = next(stream, "").strip().split("\t")
            for raw_line in stream:
                parts = raw_line.rstrip("\r\n").split("\t")
                if len(parts) < 2:
                    continue
                try:
                    frequency = int(parts[1])
                except ValueError:
                    continue
                # Dataset is sorted by descending frequency, so stop once below threshold.
                if frequency < min_count:
                    break
                word = normalize_uzbek_word(parts[0])
                if not word:
                    continue
                counts[word] += frequency
                sources[word].add(tag)
                added += 1
                if limit > 0 and added >= limit:
                    break
        print(f"  [+] {tag}: {added:,} ta qabul qilingan so'z")
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
        print(f"  [!] Hugging Face yuklanmadi: {exc}")
    return added


def collect_wikimedia_titles(
    label: str, tag: str, urls: list[str], counts: Counter, sources: dict[str, set[str]]
) -> None:
    print(f"[4/6] {label} sarlavhalari...")
    for url in urls:
        try:
            added = 0
            with open_url(url, timeout=120) as response, gzip.GzipFile(fileobj=response) as gz:
                for raw_line in gz:
                    title = raw_line.decode("utf-8", errors="ignore").strip().replace("_", " ")
                    for token in TOKEN_SPLIT.split(title):
                        word = normalize_uzbek_word(token)
                        if word:
                            counts[word] += 1
                            sources[word].add(tag)
                            added += 1
            print(f"  [+] {url}: {added:,}")
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError, EOFError) as exc:
            print(f"  [!] {url}: {exc}")


def collect_wikimedia_full_xml(
    label: str, tag: str, urls: list[str], counts: Counter,
    sources: dict[str, set[str]], max_pages: int = 50_000,
) -> None:
    """Parse real XML text elements from a bzip2 stream (no fragile </text> slicing)."""
    print(f"[5/6] {label} to'liq XML dump (max {max_pages:,} sahifa)...")
    for url in urls:
        try:
            with open_url(url, timeout=180) as response:
                with bz2.BZ2File(response, "rb") as bz_stream:
                    pages = 0
                    for _event, element in ET.iterparse(bz_stream, events=("end",)):
                        local_name = element.tag.rsplit("}", 1)[-1]
                        if local_name == "text":
                            body = " ".join(element.itertext())
                            for token in TOKEN_SPLIT.split(body):
                                word = normalize_uzbek_word(token)
                                if word:
                                    counts[word] += 1
                                    sources[word].add(tag)
                            pages += 1
                            if pages % 5_000 == 0:
                                print(f"    ... {pages:,} sahifa, {len(counts):,} unikal token")
                            if pages >= max_pages:
                                print(f"  [+] Limit: {pages:,} sahifa")
                                break
                        elif local_name == "page":
                            element.clear()
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError, EOFError, ET.ParseError) as exc:
            print(f"  [!] XML dump xatosi ({url}): {exc}")


def collect_local_dir(local_dir: Path | None, counts: Counter, sources: dict[str, set[str]]) -> None:
    if not local_dir or not local_dir.exists():
        return
    print(f"[6/6] Mahalliy manbalar: {local_dir}")
    for file_path in local_dir.rglob("*"):
        if file_path.suffix.lower() not in {".txt", ".dic", ".csv"}:
            continue
        tag = f"local:{file_path.name}"
        added = 0
        try:
            if file_path.suffix.lower() == ".csv":
                with file_path.open(encoding="utf-8-sig", newline="") as handle:
                    for row in csv.DictReader(handle):
                        raw = row.get("word") or row.get("soz") or ""
                        word = normalize_uzbek_word(raw)
                        if word:
                            counts[word] += 2
                            sources[word].add(tag)
                            added += 1
            else:
                with file_path.open(encoding="utf-8", errors="ignore") as handle:
                    for raw_line in handle:
                        parts = raw_line.strip().split()
                        if not parts:
                            continue
                        word = normalize_uzbek_word(parts[0])
                        if word:
                            counts[word] += 2
                            sources[word].add(tag)
                            added += 1
            print(f"  [+] {file_path.name}: {added:,}")
        except OSError as exc:
            print(f"  [!] {file_path}: {exc}")


def export_results(
    out_dir: Path, counts: Counter, sources: dict[str, set[str]], existing: set[str], min_freq: int
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    filtered = []
    for word, frequency in counts.most_common():
        source_list = sorted(sources[word])
        is_dictionary_source = any(
            s.startswith("hunspell:") or s.startswith("wiktionary:")
            for s in source_list
        )
        if frequency >= min_freq or is_dictionary_source:
            filtered.append({
                "word": word,
                "frequency": frequency,
                "sources": source_list,
                "source_count": len(source_list),
                "already_in_base": word in existing,
            })

    new_only = [item for item in filtered if not item["already_in_base"]]
    # Strict rule: frequency alone is NOT evidence of independent validation.
    high_confidence = [item for item in new_only if item["source_count"] >= 2]

    def write_lines(filename: str, rows: list[dict]) -> None:
        words = [row["word"] for row in rows]
        (out_dir / filename).write_text("\n".join(words) + ("\n" if words else ""), encoding="utf-8")

    write_lines("uzbek_all_words.txt", filtered)
    write_lines("uzbek_new_words_only.txt", new_only)
    write_lines("uzbek_high_confidence_new.txt", high_confidence)

    with (out_dir / "uzbek_master_lexicon.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["word", "frequency", "source_count", "sources", "already_in_base"])
        for item in filtered:
            writer.writerow([
                item["word"], item["frequency"], item["source_count"],
                "|".join(item["sources"]), item["already_in_base"],
            ])

    (out_dir / "uzbek_master_lexicon.json").write_text(
        json.dumps(filtered, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    per_source = Counter()
    for item in filtered:
        for source in item["sources"]:
            per_source[source] += 1

    report = {
        "total_unique_collected": len(filtered),
        "existing_base_size": len(existing),
        "overlap_with_existing": len(filtered) - len(new_only),
        "strictly_new_words": len(new_only),
        "high_confidence_new_words": len(high_confidence),
        "high_confidence_rule": "source_count >= 2 distinct datasets; frequency alone is not enough",
        "min_frequency_threshold": min_freq,
        "by_source": dict(per_source),
        "huggingface_dataset": "Maqsudjonpolatov/uz-lexicon-skeleton",
        "huggingface_license_and_attribution": HF_ATTRIBUTION,
    }
    (out_dir / "stats_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("\n=== NATIJA ===")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"Fayllar: {out_dir.resolve()}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="O'zbek tili korpuslaridan katta lug'at yig'uvchi skript")
    parser.add_argument("--existing", type=Path, action="append", default=[], help="Mavjud baza fayli; bir necha marta berish mumkin (.txt/.csv/.json)")
    parser.add_argument("--out-dir", type=Path, default=Path("./uzbek_baza"), help="Natija papkasi")
    parser.add_argument("--local-dir", type=Path, default=None, help="Mahalliy .txt/.dic/.csv papkasi")
    parser.add_argument("--min-freq", type=int, default=3, help="Umumiy minimal chastota")
    parser.add_argument("--hf-limit", type=int, default=100_000, help="HF unigrams qabul qilinadigan so'z limiti; 0=barchasi")
    parser.add_argument("--hf-min-count", type=int, default=100, help="HF unigrams minimal chastotasi")
    parser.add_argument("--no-huggingface", action="store_true", help="Katta Hugging Face manbasini o'tkazib yuborish")
    parser.add_argument("--full-wiki", action="store_true", help="uzwiki to'liq XML matnlarini yig'ish")
    parser.add_argument("--full-wiktionary", action="store_true", help="uzwiktionary to'liq XML matnlarini yig'ish")
    parser.add_argument("--max-pages", type=int, default=50_000, help="To'liq XML rejimidagi maksimal sahifalar")
    parser.add_argument("--extra-url", action="append", default=[], help="Qo'shimcha raw wordlist URL (takrorlash mumkin)")
    args = parser.parse_args()

    if args.min_freq < 1 or args.hf_min_count < 1 or args.hf_limit < 0:
        parser.error("Chastota kamida 1, hf-limit esa 0 yoki musbat bo'lishi kerak")

    existing: set[str] = set()
    for existing_path in args.existing:
        existing.update(load_existing_words(existing_path))
    if args.existing:
        print(f"[i] Eski bazalar: {len(existing):,} ta unikal so'z ({len(args.existing)} fayl)")

    counts: Counter = Counter()
    sources: dict[str, set[str]] = defaultdict(set)
    collect_hunspell(DEFAULT_SOURCES["hunspell"], counts, sources)
    collect_github_lists(DEFAULT_SOURCES["github"] + args.extra_url, counts, sources)
    if not args.no_huggingface:
        collect_huggingface_unigrams(HF_UNIGRAMS_URL, counts, sources, args.hf_limit, args.hf_min_count)

    if args.full_wiki:
        collect_wikimedia_full_xml("uzwiki", "uzwiki:full", DEFAULT_SOURCES["uzwiki_full"], counts, sources, args.max_pages)
    else:
        collect_wikimedia_titles("uzwiki", "uzwiki:titles", DEFAULT_SOURCES["uzwiki_titles"], counts, sources)

    if args.full_wiktionary:
        collect_wikimedia_full_xml("uzwiktionary", "wiktionary:full", DEFAULT_SOURCES["uzwiktionary_full"], counts, sources, args.max_pages)
    else:
        collect_wikimedia_titles("uzwiktionary", "wiktionary:titles", DEFAULT_SOURCES["uzwiktionary_titles"], counts, sources)

    collect_local_dir(args.local_dir, counts, sources)
    export_results(args.out_dir, counts, sources, existing, args.min_freq)


if __name__ == "__main__":
    main()