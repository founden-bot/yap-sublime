"""Sublime Text command helpers."""
import re

from .profile import (
    MAX_WORD_LENGTH, add_custom_words, clean_term, read_custom_words,
    read_dictations, read_latest_dictation, remove_custom_word, resolve_data_dir, valid_term,
)

DOWNLOAD_URL = (
    "https://yapapp.cc/download"
    "?utm_source=sublime-package-control&utm_medium=plugin&utm_campaign=sublime-dictation"
)


def split_terms(raw_text):
    out = []
    seen = set()
    for piece in re.split(r"[\r\n,;]+", raw_text or ""):
        term = clean_term(piece)
        if not valid_term(term):
            continue
        key = term.lower()
        if key not in seen:
            seen.add(key)
            out.append(term)
    return out
