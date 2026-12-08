"""
KONTEKSTO UZ — To'liq Python AI Backend + SQLite + Desktop EXE Serveri
======================================================================
Imkoniyatlari:
1. Hugging Face embedding modeli (paraphrase-multilingual-MiniLM-L12-v2 yoki multilingual-e5-large)
   yordamida 30 000+ o'zbekcha so'zning kosinus o'xshashligini oldindan hisoblash.
2. Vektorlarni embeddings.npy faylida keshlash (yangi o'yin yaratish < 0.5 soniya).
3. SQLite bazasida (game_id, word) bo'yicha 1 millisoniyadan tez qidirish.
4. O'zbek tili Kirill -> Lotin konvertori va qo'shimchalarni ajratuvchi stemmer.
5. Veb-sayt, Android APK va Windows EXE uchun tayyor CORS + REST API.
6. `--desktop` parametri bilan to'g'ridan-to'g'ri Windows/macOS dastur oynasida ochish (PyWebView).

Ishga tushirish:
    python backend.py                 -> Veb-server (http://localhost:8000)
    python backend.py --desktop       -> Desktop ilova oynasi (EXE uchun)
    python backend.py --new-game kitob -> Yangi yashirin so'zni AI bilan hisoblash
"""

import argparse
import hashlib
import json
import os
import random
import re
import sqlite3
import sys
import threading
import time
from datetime import date
from pathlib import Path
from typing import List, Optional, Set

import numpy as np
import uvicorn
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# ==============================================================================
# SOZLAMALAR
# ==============================================================================
BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
DATA_DIR = Path(__file__).resolve().parent

DB_PATH = DATA_DIR / "contexto_uz.db"
WORDS_FILE = DATA_DIR / "uzbek_words.txt"
EMBEDDINGS_CACHE = DATA_DIR / "embeddings.npy"  # Legacy cache path; mode caches are separate.
WWW_DIR = BASE_DIR / "www"
INDEX_HTML_PATH = WWW_DIR / "index.html"
LEXICON_DATA_FILE = WWW_DIR / "lexicon-data.json"

# Model tanlovi: tezlik uchun MiniLM, eng yuqori aniqlik uchun intfloat/multilingual-e5-large
MODEL_NAME = os.getenv(
    "KONTEKSTO_MODEL",
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
)

STARTER_UZBEK_WORDS = [
    "kitob", "kutubxona", "sahifa", "daftar", "qalam", "ruchka", "maktab", "dars",
    "ustoz", "o'qituvchi", "o'quvchi", "talaba", "universitet", "bilim", "ilm", "fan",
    "matematika", "fizika", "tarix", "adabiyot", "geografiya", "til", "so'z", "harf",
    "matn", "maqola", "roman", "hikoya", "she'r", "shoir", "yozuvchi", "muallif",
    "osh", "palov", "somsa", "manti", "lag'mon", "shashlik", "sho'rva", "non", "patir",
    "guruch", "sabzi", "piyoz", "go'sht", "yog'", "tuz", "zira", "pomidor", "bodring",
    "kartoshka", "olma", "anor", "uzum", "shaftoli", "o'rik", "qovun", "tarvuz", "choy",
    "qahva", "oshxona", "qozon", "piyola", "choynak", "dasturxon", "oshpaz", "choyxona",
    "quyosh", "oy", "yulduz", "osmon", "bulut", "yomg'ir", "qor", "shamol", "nur",
    "harorat", "bahor", "yoz", "kuz", "qish", "tabiat", "yer", "tog'", "cho'qqi",
    "o'rmon", "bog'", "daraxt", "gul", "suv", "daryo", "ko'l", "dengiz", "okean",
    "kompyuter", "noutbuk", "telefon", "smartfon", "ekran", "klaviatura", "dastur",
    "ilova", "kod", "dasturchi", "internet", "sayt", "server", "robot", "texnologiya",
    "futbol", "to'p", "darvoza", "stadion", "jamoa", "o'yinchi", "murabbiy", "gol",
    "chempion", "sport", "yugurish", "suzish", "kurash", "shaxmat", "musiqa", "qo'shiq",
    "kuy", "dutor", "rubob", "doira", "gitara", "pianino", "teatr", "kino", "film",
    "rassom", "muzey", "san'at", "madaniyat", "bayram", "navro'z", "shahar", "poytaxt",
    "toshkent", "samarqand", "buxoro", "xiva", "qishloq", "mahalla", "ko'cha", "bino",
    "uy", "mashina", "avtobus", "metro", "poyezd", "samolyot", "aeroport", "sayohat",
    "oila", "ona", "ota", "bola", "do'st", "inson", "yurak", "miya", "sog'liq",
    "shifokor", "ish", "kasb", "pul", "bozor", "vaqt", "baxt", "sevgi", "orzu", "hayvon",
    "ot", "qush", "burgut", "baliq", "sher"
]


# ==============================================================================
# O'ZBEK TILI NLP (KIRILL -> LOTIN VA STEMMER)
# ==============================================================================
CYRILLIC_RE = re.compile(r"[а-яёўқғҳ]", re.IGNORECASE)
VOWELS_CYR = set("аеёиоуўэюя")
CYR_TO_LAT_MAP = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "ё": "yo",
    "ж": "j", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l",
    "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s",
    "т": "t", "у": "u", "ф": "f", "х": "x", "ч": "ch", "ш": "sh",
    "ъ": "'", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    "ў": "o'", "қ": "q", "ғ": "g'", "ҳ": "h",
}

UZBEK_SUFFIXES = [
    "larimizdan", "laringizdan", "larimizga", "laringizga", "larimizni", "laringizni",
    "larimizda", "laringizda", "laridan", "lariga", "larini", "larida", "larning",
    "imizdan", "ingizdan", "imizga", "ingizga", "imizni", "ingizni", "imizda", "ingizda",
    "lardan", "larga", "larni", "larda", "larim", "laring", "lari",
    "gacha", "dagi", "ning", "imiz", "ingiz", "chilik",
    "dan", "lar", "lik", "siz", "chi", "miz", "ngiz",
    "ni", "ga", "ka", "qa", "da", "ta", "im", "ing", "si", "li", "i",
]


def cyrillic_to_latin(text: str) -> str:
    lower = text.lower()
    out = []
    for i, ch in enumerate(lower):
        prev = lower[i - 1] if i > 0 else ""
        if ch == "е":
            out.append("ye" if (i == 0 or prev in VOWELS_CYR or prev in "ъь") else "e")
        elif ch == "ц":
            out.append("ts" if (i > 0 and prev in VOWELS_CYR) else "s")
        else:
            out.append(CYR_TO_LAT_MAP.get(ch, ch))
    return "".join(out)


def normalize_uzbek(raw: str) -> str:
    w = raw.strip().lower()
    if CYRILLIC_RE.search(w):
        w = cyrillic_to_latin(w)
    w = re.sub(r"[‘’`ʻʼʹ′]", "'", w)
    w = re.sub(r"[^a-z']", "", w)
    return w


def stem_uzbek(word: str, vocab: Set[str]) -> str:
    if word in vocab:
        return word
    current = word
    for _ in range(3):
        matched = False
        for suf in UZBEK_SUFFIXES:
            if len(current) - len(suf) >= 2 and current.endswith(suf):
                cand = current[: -len(suf)]
                if cand in vocab:
                    return cand
                if cand.endswith("g'") and (cand[:-2] + "q") in vocab:
                    return cand[:-2] + "q"
                if cand.endswith("g") and (cand[:-1] + "k") in vocab:
                    return cand[:-1] + "k"
                current = cand
                matched = True
                break
        if not matched:
            break
    return current if current in vocab else word


# ==============================================================================
# MA'LUMOTLAR BAZASI (SQLITE)
# ==============================================================================
def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS games (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            secret_word TEXT NOT NULL,
            created_date TEXT NOT NULL,
            total_words INTEGER NOT NULL,
            word_mode TEXT NOT NULL DEFAULT 'adabiy'
        )
        """
    )
    game_columns = {row["name"] for row in cur.execute("PRAGMA table_info(games)").fetchall()}
    if "word_mode" not in game_columns:
        cur.execute("ALTER TABLE games ADD COLUMN word_mode TEXT NOT NULL DEFAULT 'adabiy'")
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS rankings (
            game_id INTEGER NOT NULL,
            word TEXT NOT NULL,
            rank INTEGER NOT NULL,
            similarity REAL NOT NULL,
            PRIMARY KEY (game_id, word),
            FOREIGN KEY (game_id) REFERENCES games(id)
        )
        """
    )
    cur.execute("CREATE INDEX IF NOT EXISTS idx_rankings_rank ON rankings(game_id, rank)")
    conn.commit()
    conn.close()


# ==============================================================================
# AI EMBEDDING ENGINE (HUGGING FACE SENTENCE-TRANSFORMERS)
# ==============================================================================
def normalize_word_mode(word_mode: str) -> str:
    return "all" if str(word_mode).lower() == "all" else "adabiy"


def ensure_wordlist(word_mode: str = "adabiy") -> List[str]:
    """Starter and curated app words; dialect entries remain opt-in."""
    mode = normalize_word_mode(word_mode)
    raw_lines = list(STARTER_UZBEK_WORDS)
    if WORDS_FILE.exists():
        raw_lines.extend(WORDS_FILE.read_text(encoding="utf-8", errors="ignore").splitlines())

    if LEXICON_DATA_FILE.exists():
        try:
            payload = json.loads(LEXICON_DATA_FILE.read_text(encoding="utf-8"))
            for item in payload.get("entries", []):
                if item.get("type") == "adabiy" or (mode == "all" and item.get("type") == "sheva"):
                    raw_lines.append(item.get("word", ""))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"[OGOHLANTIRISH] Kengaytirilgan lug'at o'qilmadi: {exc}")

    seen = set()
    words = []
    for line in raw_lines:
        w = normalize_uzbek(line)
        if len(w) >= 2 and w not in seen:
            seen.add(w)
            words.append(w)
    return words


def load_or_compute_embeddings(words: List[str], word_mode: str = "adabiy") -> np.ndarray:
    """Cache embeddings by selected word mode and exact vocabulary hash."""
    mode = normalize_word_mode(word_mode)
    signature = hashlib.sha256("\n".join(words).encode("utf-8")).hexdigest()
    cache_path = DATA_DIR / f"embeddings_{mode}.npy"
    signature_path = DATA_DIR / f"embeddings_{mode}.sha256"

    if cache_path.exists() and signature_path.exists():
        try:
            cached_signature = signature_path.read_text(encoding="ascii").strip()
            emb = np.load(cache_path, allow_pickle=False)
            if cached_signature == signature and emb.ndim == 2 and emb.shape[0] == len(words):
                return emb
        except (OSError, ValueError):
            pass

    print(f"[AI] Model yuklanmoqda: {MODEL_NAME} ...")
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(MODEL_NAME)
    texts = [f"passage: {w}" for w in words] if "e5" in MODEL_NAME.lower() else words
    print(f"[AI] {len(words)} ta so'z ({mode}) vektorga aylantirilmoqda...")
    emb = model.encode(texts,batch_size=128,show_progress_bar=True,normalize_embeddings=True)
    emb = np.asarray(emb,dtype=np.float32)
    np.save(cache_path,emb)
    signature_path.write_text(signature,encoding="ascii")
    print(f"[AI] Vektorlar saqlandi: {cache_path}")
    return emb


def create_game_with_ai(secret_word: Optional[str] = None, word_mode: str = "adabiy") -> int:
    mode = normalize_word_mode(word_mode)
    words = ensure_wordlist(mode)
    if not words:
        raise ValueError("Tanlangan lug'at rejimida so'z topilmadi.")
    secret = random.choice(words) if secret_word is None else normalize_uzbek(secret_word)
    if secret not in words:
        raise ValueError(f"'{secret}' so'zi tanlangan lug'at rejimida mavjud emas.")

    embeddings = load_or_compute_embeddings(words,mode)
    secret_idx = words.index(secret)
    sims = embeddings @ embeddings[secret_idx]
    sims[secret_idx] = 2.0
    order = np.argsort(-sims)

    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO games (secret_word, created_date, total_words, word_mode) VALUES (?, ?, ?, ?)",
        (secret,date.today().isoformat(),len(words),mode),
    )
    game_id = cur.lastrowid
    rows = [
        (game_id,words[idx],rank,float(min(1.0,max(-1.0,sims[idx]))))
        for rank,idx in enumerate(order,start=1)
    ]
    cur.executemany("INSERT INTO rankings (game_id, word, rank, similarity) VALUES (?, ?, ?, ?)",rows)
    conn.commit()
    conn.close()
    print(f"[OK] O'yin #{game_id} yaratildi! Yashirin so'z: {secret} ({len(words)} so'z, {mode}).")
    return game_id


# ==============================================================================
# FASTAPI REST SERVERI
# ==============================================================================
app = FastAPI(title="Konteksto UZ AI API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

VOCAB_SET: Set[str] = set()


class GuessRequest(BaseModel):
    word: str
    game_id: int = 1


class NewGameRequest(BaseModel):
    secret_word: str
    word_mode: str = "adabiy"


class StartGameRequest(BaseModel):
    secret_word: Optional[str] = None
    word_mode: str = "adabiy"


@app.on_event("startup")
def on_startup():
    global VOCAB_SET
    init_db()
    VOCAB_SET = set(ensure_wordlist("adabiy"))

    conn = get_db()
    count = conn.execute("SELECT COUNT(*) FROM games").fetchone()[0]
    conn.close()
    if count == 0:
        print("[INIT] Baza bo'sh. Birinchi AI o'yin yaratilmoqda ('kitob')...")
        try:
            create_game_with_ai("kitob","adabiy")
        except Exception as exc:
            print(f"[OGOHLANTIRISH] AI model yuklanmadi ({exc}).")
            print("Avval `pip install sentence-transformers` o'rnating.")


@app.get("/")
def serve_web():
    if INDEX_HTML_PATH.exists():
        return FileResponse(INDEX_HTML_PATH)
    return {"message": "Konteksto UZ API ishlayapti. www/index.html faylini joylashtiring."}


@app.get("/api/health")
def health():
    conn = get_db()
    games_count = conn.execute("SELECT COUNT(*) FROM games").fetchone()[0]
    conn.close()
    return {
        "status": "ok",
        "model": MODEL_NAME,
        "total_words": len(ensure_wordlist("adabiy")),
        "all_words": len(ensure_wordlist("all")),
        "games_count": games_count,
    }


@app.get("/api/game/{game_id}")
def get_game_info(game_id: int):
    conn = get_db()
    row = conn.execute(
        "SELECT id, created_date, total_words, word_mode FROM games WHERE id = ?", (game_id,)
    ).fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Bunday o'yin topilmadi.")
    return {
        "game_id": row["id"],
        "date": row["created_date"],
        "total_words": row["total_words"],
        "word_mode": row["word_mode"],
    }


@app.post("/api/game/start")
def start_game(payload: StartGameRequest):
    mode = normalize_word_mode(payload.word_mode)
    try:
        game_id = create_game_with_ai(payload.secret_word,mode)
    except ValueError as exc:
        raise HTTPException(status_code=400,detail=str(exc))
    return {"game_id":game_id,"total_words":len(ensure_wordlist(mode)),"word_mode":mode}


@app.post("/api/guess")
def make_guess(payload: GuessRequest):
    norm = normalize_uzbek(payload.word)
    if len(norm) < 2:
        raise HTTPException(status_code=400, detail="To'liq o'zbekcha so'z kiriting.")

    conn = get_db()
    game = conn.execute("SELECT word_mode FROM games WHERE id = ?",(payload.game_id,)).fetchone()
    if not game:
        conn.close()
        raise HTTPException(status_code=404,detail="Bunday o'yin topilmadi.")
    game_mode = normalize_word_mode(game["word_mode"])
    vocab = set(ensure_wordlist(game_mode))
    stemmed = stem_uzbek(norm,vocab)
    row = conn.execute(
        "SELECT word, rank, similarity FROM rankings WHERE game_id = ? AND word = ?",
        (payload.game_id, stemmed),
    ).fetchone()
    conn.close()

    if not row:
        raise HTTPException(
            status_code=404,
            detail=f"'{payload.word}' so'zi lug'atda topilmadi.",
        )

    return {
        "word": row["word"],
        "original": payload.word,
        "rank": row["rank"],
        "similarity": round(row["similarity"], 4),
        "is_win": row["rank"] == 1,
        "word_mode": game_mode,
    }


@app.get("/api/hint/{game_id}")
def get_hint(game_id: int, best_rank: int = Query(default=100, ge=2)):
    target_rank = max(2, best_rank // 2)
    conn = get_db()
    row = conn.execute(
        "SELECT word, rank, similarity FROM rankings WHERE game_id = ? AND rank = ?",
        (game_id, target_rank),
    ).fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Maslahat topilmadi.")
    return {"word": row["word"], "rank": row["rank"], "sim": row["similarity"]}


@app.get("/api/top/{game_id}")
def get_top_words(game_id: int, limit: int = Query(default=20, ge=1, le=100)):
    conn = get_db()
    rows = conn.execute(
        "SELECT word, rank, similarity FROM rankings WHERE game_id = ? ORDER BY rank ASC LIMIT ?",
        (game_id, limit),
    ).fetchall()
    conn.close()
    return {
        "game_id": game_id,
        "words": [{"word": r["word"], "rank": r["rank"], "sim": r["similarity"]} for r in rows],
    }


@app.post("/api/admin/new-game")
def admin_new_game(payload: NewGameRequest):
    try:
        game_id = create_game_with_ai(payload.secret_word,payload.word_mode)
    except ValueError as exc:
        raise HTTPException(status_code=400,detail=str(exc))
    return {"status": "created", "game_id": game_id}


# ==============================================================================
# STATIK FAYLLAR (eng oxirida, API yo'nalishlarini bosib ketmasligi uchun)
# ==============================================================================
@app.get("/{filename:path}", include_in_schema=False)
def serve_static(filename: str):
    if filename.startswith("api/"):
        raise HTTPException(status_code=404, detail="Topilmadi")
    target = (WWW_DIR / filename).resolve()
    if WWW_DIR.resolve() in target.parents and target.is_file():
        return FileResponse(target)
    raise HTTPException(status_code=404, detail="Topilmadi")


# ==============================================================================
# ISHGA TUSHIRISH (VEB-SERVER YOKI DESKTOP .EXE OYNASI)
# ==============================================================================
def run_desktop_window(port: int = 8000):
    """Windows/macOS uchun alohida ilova oynasini ochadi (PyInstaller EXE bilan mos)."""
    import webview

    server_thread = threading.Thread(
        target=lambda: uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning"),
        daemon=True,
    )
    server_thread.start()
    time.sleep(1.0)

    webview.create_window(
        "KONTEKSTO UZ — O'zbekcha So'z Topish O'yini",
        f"http://127.0.0.1:{port}",
        width=520,
        height=820,
        min_size=(380, 620),
    )
    webview.start()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Konteksto UZ Server va Desktop Ilova")
    parser.add_argument("--desktop", action="store_true", help="Desktop ilova oynasida ochish")
    parser.add_argument("--port", type=int, default=8000, help="Server porti")
    parser.add_argument("--new-game", type=str, help="Yangi yashirin so'z bilan AI o'yin yaratish")
    args = parser.parse_args()

    init_db()
    if args.new_game:
        create_game_with_ai(args.new_game)
    elif args.desktop:
        run_desktop_window(args.port)
    else:
        uvicorn.run(app, host="0.0.0.0", port=args.port)