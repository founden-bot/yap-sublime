"""Pure-Python local storage helpers shared by Yap for Anki and Sublime Text.

Reads Yap's local SQLite dictation history read-only and updates custom-words.json
with atomic 0600 writes on POSIX. History requires Python 3.4+ with SQLite URI support.
"""

import glob
import json
import os
import re
import sys
import tempfile
from urllib.parse import quote

MAX_WORD_LENGTH = 64
MAX_WORDS = 1000
DELIVERED_STATUSES = ("inserted", "sent", "copied")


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
    if sys.version_info < (3, 4):
        raise RuntimeError("Update to Sublime Text 4 to use local dictation history.")
    import sqlite3
    posix_path = os.path.abspath(db_path).replace("\\", "/")
    if not posix_path.startswith("/"):
        posix_path = "/" + posix_path
    uri = "file:{}?mode=ro".format(quote(posix_path, safe="/:"))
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


def valid_term(term):
    return len(term.encode("utf-16-le")) <= 2 * MAX_WORD_LENGTH and any(c.isalnum() for c in term)


def _snapshot(filename):
    try:
        with open(filename, "rb") as fh:
            return fh.read()
    except FileNotFoundError:
        return None


def _unique_keys(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate keys in the Yap Words file. Nothing was changed.")
    return obj


def _load(data_dir):
    filename = os.path.join(data_dir, "custom-words.json")
    original = _snapshot(filename)
    if original is None:
        return filename, original, {"words": [], "declined": []}
    # Keep the entire object. Declined suggestions and future fields are not ours to edit.
    obj = json.loads(original.decode("utf-8"), object_pairs_hook=_unique_keys)
    if not (isinstance(obj, dict) and isinstance(obj.get("words"), list)
            and isinstance(obj.get("declined", []), list)
            and all(isinstance(item, dict) and isinstance(item.get("word"), str)
                    and isinstance(item.get("heard"), list)
                    and all(isinstance(form, str) for form in item["heard"])
                    for item in obj["words"])):
        raise ValueError("Unrecognized Yap Words file. Nothing was changed.")
    return filename, original, obj


def read_custom_words(data_dir):
    _, _, obj = _load(data_dir)
    return obj["words"], obj.get("declined", [])


def _save(filename, original, obj):
    folder = os.path.dirname(filename)
    os.makedirs(folder, mode=0o700, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".yap-words-", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(obj, fh, ensure_ascii=False, allow_nan=False)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        if os.path.islink(filename) or _snapshot(filename) != original:
            raise ValueError("Your Words file changed. Quit Yap and try again.")
        os.replace(temp, filename)
    finally:
        if os.path.exists(temp):
            os.remove(temp)


def add_custom_words(data_dir, terms):
    filename, original, obj = _load(data_dir)
    words = obj["words"]
    existing = set(item["word"].lower() for item in words)
    added = []
    skipped = []
    for raw_term in terms:
        term = clean_term(raw_term)
        if not term:
            continue
        if not valid_term(term):
            raise ValueError("Each term must contain a letter or number and fit in 64 characters.")
        key = term.lower()
        if key in existing:
            skipped.append(term)
            continue
        existing.add(key)
        words.append({"word": term, "heard": []})
        added.append(term)
    if added:
        if len(words) > MAX_WORDS:
            raise ValueError("Yap holds {} words. Remove {} terms and try again.".format(
                MAX_WORDS, len(words) - MAX_WORDS))
        _save(filename, original, obj)
    return (added, skipped, len(words))


def remove_custom_word(data_dir, word):
    target = clean_term(word).lower()
    filename, original, obj = _load(data_dir)
    words = obj["words"]
    kept = [item for item in words if item["word"].lower() != target]
    if len(kept) == len(words):
        return False
    obj["words"] = kept
    _save(filename, original, obj)
    return True
