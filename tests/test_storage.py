import ast
import json
import os
import sqlite3
import tempfile
import time
import unittest

from yap_core import storage


class TestYapSublimeStorage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def _create_history_db(self, data_dir, rows):
        hist_dir = os.path.join(data_dir, "dictation-history")
        os.makedirs(hist_dir, exist_ok=True)
        db = os.path.join(hist_dir, "history.sqlite")
        conn = sqlite3.connect(db)
        conn.execute(
            "CREATE TABLE dictations ("
            "id TEXT PRIMARY KEY, text TEXT, created_at INTEGER, status TEXT, word_count INTEGER)"
        )
        conn.executemany("INSERT INTO dictations VALUES (?, ?, ?, ?, ?)", rows)
        conn.commit()
        conn.close()
        return db

    def test_resolve_prefers_most_recent_edition_on_macos(self):
        direct = os.path.join(self.root, "Library", "Application Support", "Yap")
        mas = os.path.join(
            self.root,
            "Library",
            "Containers",
            "cc.yapapp.mac",
            "Data",
            "Library",
            "Application Support",
            "Yap",
        )
        os.makedirs(direct)
        os.makedirs(mas)
        f1 = os.path.join(direct, "custom-words.json")
        f2 = os.path.join(mas, "custom-words.json")
        with open(f1, "w", encoding="utf-8") as fh:
            fh.write('{"words":[],"declined":[]}\n')
        with open(f2, "w", encoding="utf-8") as fh:
            fh.write('{"words":[],"declined":[]}\n')
        old = time.time() - 3600
        now = time.time()
        os.utime(f1, (old, old))
        os.utime(f2, (now, now))

        found = storage.resolve_data_dir(platform="darwin", home=self.root)
        self.assertIsNotNone(found)
        self.assertEqual(found[0], mas)
        self.assertEqual(found[1], "Mac App Store")

    def test_read_dictations_filters_and_orders(self):
        self._create_history_db(
            self.root,
            [
                ("1", "First dictation", 1000, "inserted", 2),
                ("2", "Cancelled take", 2000, "cancelled", 2),
                ("3", "Latest dictation\r\nline two", 3000, "copied", 4),
            ],
        )
        items = storage.read_dictations(self.root)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["id"], "3")
        self.assertEqual(items[0]["text"], "Latest dictation\nline two")
        self.assertEqual(storage.read_latest_dictation(self.root), "Latest dictation\nline two")

    def test_add_and_remove_custom_words_atomic_0600(self):
        added, skipped, total = storage.add_custom_words(self.root, ["Parakeet", "SupabaseClient", "parakeet"])
        self.assertEqual(added, ["Parakeet", "SupabaseClient"])
        self.assertEqual(skipped, ["parakeet"])
        self.assertEqual(total, 2)

        words_file = os.path.join(self.root, "custom-words.json")
        if os.name == "posix":
            mode = os.stat(words_file).st_mode & 0o777
            self.assertEqual(mode, 0o600)

        words, _ = storage.read_custom_words(self.root)
        self.assertEqual([w["word"] for w in words], ["Parakeet", "SupabaseClient"])

        removed = storage.remove_custom_word(self.root, "supabaseclient")
        self.assertTrue(removed)
        words_after, _ = storage.read_custom_words(self.root)
        self.assertEqual([w["word"] for w in words_after], ["Parakeet"])

    def test_returning_profile_survives_add_remove_and_repeat(self):
        target = os.path.join(self.root, "custom-words.json")
        source = {
            "words": [{"word": "Kyiv", "heard": ["Keeve"], "language": "uk"}],
            "declined": [{"word": "Test", "heard": str(i), "extra": True} for i in range(2501)],
            "settings": {"unknown": 42},
        }
        with open(target, "w", encoding="utf-8") as fh:
            json.dump(source, fh)
        self.assertEqual(storage.add_custom_words(self.root, ["São Paulo"])[0], ["São Paulo"])
        with open(target, "rb") as fh:
            first = fh.read()
        self.assertEqual(storage.add_custom_words(self.root, ["são paulo"])[0], [])
        with open(target, "rb") as fh:
            self.assertEqual(fh.read(), first)
        self.assertTrue(storage.remove_custom_word(self.root, "São Paulo"))
        with open(target, "r", encoding="utf-8") as fh:
            self.assertEqual(json.load(fh), source)

    def test_unrecognized_file_never_overwritten(self):
        target = os.path.join(self.root, "custom-words.json")
        for raw in ('{', '{}', '[]', '{"words":{}}', '{"words":[{"word":"old","heard":[42]}]}',
                    '{"words":[],"declined":{}}', '{"words":[],"words":[]}'):
            with open(target, "w", encoding="utf-8") as fh:
                fh.write(raw)
            with self.assertRaises(ValueError):
                storage.add_custom_words(self.root, ["test"])
            with self.assertRaises(ValueError):
                storage.remove_custom_word(self.root, "old")
            with open(target, "r", encoding="utf-8") as fh:
                self.assertEqual(fh.read(), raw)

    def test_capacity_is_all_or_nothing(self):
        storage.add_custom_words(self.root, ["Term%d" % i for i in range(999)])
        for terms in (["one", "two"], ["a" * 63 + "\U0001f600"], ["..."]):
            with self.assertRaises(ValueError):
                storage.add_custom_words(self.root, terms)
        self.assertEqual(storage.add_custom_words(self.root, ["Term1", "last"])[2], 1000)
        self.assertFalse(any(f.startswith(".yap-words-") for f in os.listdir(self.root)))

    def test_concurrent_edit_kept(self):
        from unittest.mock import patch
        from yap_core import profile
        storage.add_custom_words(self.root, ["First"])
        target = os.path.join(self.root, "custom-words.json")
        current = profile._snapshot
        def race(filename):
            if any(f.startswith(".yap-words-") for f in os.listdir(self.root)):
                with open(target, "w", encoding="utf-8") as fh:
                    fh.write('{"words":[],"updated":true}')
            return current(filename)
        with patch.object(profile, "_snapshot", side_effect=race):
            with self.assertRaises(ValueError):
                storage.add_custom_words(self.root, ["Second"])
        with open(target, "r", encoding="utf-8") as fh:
            self.assertTrue(json.load(fh)["updated"])
        self.assertEqual(os.listdir(self.root), ["custom-words.json"])

    def test_history_in_path_with_uri_symbols_and_unicode(self):
        folder = os.path.join(self.root, "Étude #2%")
        db = self._create_history_db(folder, [("1", "Saved", 100, "copied", 1)])
        self.assertEqual(storage.read_latest_dictation(folder), "Saved")
        from yap_core import profile
        conn = profile._connect_readonly(db)
        try:
            with self.assertRaises(sqlite3.OperationalError):
                conn.execute("DELETE FROM dictations")
        finally:
            conn.close()

    def test_split_terms_and_max_length(self):
        too_long = "x" * (storage.MAX_WORD_LENGTH + 1)
        terms = storage.split_terms("Dr. Kowalczyk, Yap;\nParakeet, parakeet, " + too_long)
        self.assertEqual(terms, ["Dr. Kowalczyk", "Yap", "Parakeet"])

    def test_python_files_parse_cleanly_and_no_em_dash(self):
        pkg_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for rel in ("yap_dictation.py", os.path.join("yap_core", "profile.py"), os.path.join("yap_core", "storage.py"), "README.md"):
            full = os.path.join(pkg_dir, rel)
            with open(full, "r", encoding="utf-8") as fh:
                content = fh.read()
            self.assertNotIn("\u2014", content, "Em-dash found in " + rel)
            if rel.endswith(".py"):
                ast.parse(content, filename=rel)


if __name__ == "__main__":
    unittest.main()
