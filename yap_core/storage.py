"""Pure-Python local storage helpers for Yap Dictation in Sublime Text 3 and 4.

Reads Yap's local SQLite dictation history read-only and updates custom-words.json
with atomic 0600 writes on POSIX. Compatible with Python 3.3+ and makes zero network
requests.
"""

import glob
import json
import os
import re
import sqlite3
import sys
import uuid

MAX_WORD_LENGTH = 64
MAX_DECLINED = 2000
DELIVERED_STATUSES = ("inserted", "sent", "copied")
DOWNLOAD_URL = (
    "https://yapapp.cc/download"
    "?utm_source=sublime-package-control&utm_medium=plugin&utm_campaign=sublime-dictation"
)


def clean_term(value):
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def candidate_data_dirs(platform=None, home=None, appdata=None, localappdata=None, xdg_config=None):
    plat = platform or sys.platform
    home_dir = home or os.path.expanduser("~")
    if plat == "darwin":
        return [
            (os.path.join(home_dir, "Library", "Application Support", "Yap"), "Direct / Setapp"),
            (
                os.path.join(
                    home_dir,
                    "Library",
                    "Containers",
                    "cc.yapapp.mac",
                    "Data",
                    "Library",
                    "Application Support",
                    "Yap",
                ),
                "Mac App Store",
            ),
        ]
    if plat.startswith("win"):
        roaming = appdata or os.environ.get("APPDATA") or os.path.join(home_dir, "AppData", "Roaming")
        local = localappdata or os.environ.get("LOCALAPPDATA") or os.path.join(home_dir, "AppData", "Local")
        dirs = [(os.path.join(roaming, "Yap"), "Windows Direct")]
        msix_pattern = os.path.join(local, "Packages", "*Yap*", "LocalCache", "Roaming", "Yap")
        for match in sorted(glob.glob(msix_pattern)):
            dirs.append((match, "Microsoft Store"))
        return dirs
    base = xdg_config or os.environ.get("XDG_CONFIG_HOME") or os.path.join(home_dir, ".config")
    return [(os.path.join(base, "Yap"), "Yap")]


def _dir_mtime(directory):
    best = 0.0
    for rel in (
        "custom-words.json",
        os.path.join("dictation-history", "history.sqlite-wal"),
        os.path.join("dictation-history", "history.sqlite"),
        ".",
    ):
        target = os.path.join(directory, rel)
        try:
            best = max(best, os.stat(target).st_mtime)
        except OSError:
            continue
    return best


def resolve_data_dir(platform=None, home=None, appdata=None, localappdata=None, xdg_config=None):
    override = os.environ.get("YAP_DATA_DIR")
    if override:
        return (override, "Custom")
    candidates = candidate_data_dirs(
        platform=platform,
        home=home,
        appdata=appdata,
        localappdata=localappdata,
        xdg_config=xdg_config,
    )
    existing = [pair for pair in candidates if os.path.isdir(pair[0])]
    if existing:
        existing.sort(key=lambda pair: _dir_mtime(pair[0]), reverse=True)
        return existing[0]
    return None


def _connect_readonly(db_path):
    posix_path = db_path.replace("\\", "/")
    if not posix_path.startswith("/"):
        posix_path = "/" + posix_path
    uri = "file:{}?mode=ro".format(posix_path)
    return sqlite3.connect(uri, uri=True, timeout=2.0)


def read_dictations(data_dir, limit=100):
    db_path = os.path.join(data_dir, "dictation-history", "history.sqlite")
    if not os.path.isfile(db_path):
        return []
    conn = _connect_readonly(db_path)
    try:
        rows = conn.execute(
            "SELECT id, text, created_at, status, word_count FROM dictations "
            "WHERE status IN (?, ?, ?) AND text IS NOT NULL AND trim(text) != '' "
            "ORDER BY created_at DESC LIMIT ?",
            (DELIVERED_STATUSES[0], DELIVERED_STATUSES[1], DELIVERED_STATUSES[2], int(limit)),
        ).fetchall()
        out = []
        for row in rows:
            text = str(row[1]).replace("\r\n", "\n").strip()
            if not text:
                continue
            out.append({
                "id": str(row[0]),
                "text": text,
                "created_at": int(row[2] or 0),
                "status": str(row[3] or ""),
                "word_count": int(row[4] or len(text.split())),
            })
        return out
    finally:
        conn.close()


def read_latest_dictation(data_dir):
    items = read_dictations(data_dir, limit=1)
    return items[0]["text"] if items else None


def read_custom_words(data_dir):
    words_file = os.path.join(data_dir, "custom-words.json")
    words = []
    declined = []
    if not os.path.isfile(words_file):
        return (words, declined)
    with open(words_file, "r", encoding="utf-8") as fh:
        raw = json.load(fh)
    if isinstance(raw, dict):
        for item in raw.get("words", []):
            if isinstance(item, dict) and isinstance(item.get("word"), str) and isinstance(item.get("heard"), list):
                heard = [h for h in item["heard"] if isinstance(h, str)]
                words.append({"word": item["word"], "heard": heard})
        for dec in raw.get("declined", []):
            if isinstance(dec, dict) and isinstance(dec.get("word"), str) and isinstance(dec.get("heard"), str):
                declined.append({"word": dec["word"], "heard": dec["heard"]})
        if len(declined) > MAX_DECLINED:
            declined = declined[-MAX_DECLINED:]
    return (words, declined)


def _write_custom_words_atomic(data_dir, words, declined):
    if not os.path.isdir(data_dir):
        os.makedirs(data_dir)
    words_file = os.path.join(data_dir, "custom-words.json")
    tmp_file = os.path.join(data_dir, ".custom-words.{}.tmp".format(uuid.uuid4().hex))
    payload = json.dumps({"words": words, "declined": declined}, ensure_ascii=False) + "\n"
    try:
        with open(tmp_file, "w", encoding="utf-8") as fh:
            fh.write(payload)
        if os.name == "posix":
            try:
                os.chmod(tmp_file, 0o600)
            except OSError:
                pass
        os.replace(tmp_file, words_file)
    except Exception:
        try:
            if os.path.exists(tmp_file):
                os.remove(tmp_file)
        except OSError:
            pass
        raise


def split_terms(raw_text):
    out = []
    seen = set()
    for piece in re.split(r"[\r\n,;]+", raw_text or ""):
        term = clean_term(piece)
        if not term or len(term) > MAX_WORD_LENGTH:
            continue
        key = term.lower()
        if key not in seen:
            seen.add(key)
            out.append(term)
    return out


def add_custom_words(data_dir, terms):
    words, declined = read_custom_words(data_dir)
    existing = set(item["word"].lower() for item in words)
    added = []
    skipped = []
    for raw_term in terms:
        term = clean_term(raw_term)
        if not term or len(term) > MAX_WORD_LENGTH:
            continue
        key = term.lower()
        if key in existing:
            skipped.append(term)
            continue
        existing.add(key)
        words.append({"word": term, "heard": []})
        added.append(term)
    if added:
        _write_custom_words_atomic(data_dir, words, declined)
    return (added, skipped, len(words))


def remove_custom_word(data_dir, word):
    target = clean_term(word).lower()
    words, declined = read_custom_words(data_dir)
    kept = [item for item in words if item["word"].lower() != target]
    if len(kept) == len(words):
        return False
    _write_custom_words_atomic(data_dir, kept, declined)
    return True
