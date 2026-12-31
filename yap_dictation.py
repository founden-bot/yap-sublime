"""Sublime Text 3 & 4 plugin for Yap offline voice dictation.

Reads Yap's local SQLite dictation history read-only and manages local Custom Words
strictly on your computer. Zero network requests, zero telemetry.
"""

import os
import subprocess
import sys
import time
import webbrowser

import sublime
import sublime_plugin

from .yap_core import storage


def _format_age(created_ms):
    if not created_ms:
        return ""
    seconds = max(0, int(time.time() - (created_ms / 1000.0)))
    if seconds < 60:
        return "just now"
    if seconds < 3600:
        return "{}m ago".format(seconds // 60)
    if seconds < 86400:
        return "{}h ago".format(seconds // 3600)
    return "{}d ago".format(seconds // 86400)


def _prompt_install():
    if sublime.ok_cancel_dialog(
        "Yap is not installed on this computer yet.\n\n"
        "Yap is a private, on-device voice dictation app for Mac and Windows "
        "powered by local speech models with zero cloud uploads.\n\n"
        "Open yapapp.cc/download to install Yap?",
        "Open Download Page",
    ):
        webbrowser.open(storage.DOWNLOAD_URL)


class YapInsertTextCommand(sublime_plugin.TextCommand):
    """Internal helper to insert dictated text at every active cursor."""

    def run(self, edit, text=""):
        if not text:
            return
        for region in reversed(list(self.view.sel())):
            self.view.replace(edit, region, text)


class YapInsertLastDictationCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        found = storage.resolve_data_dir()
        if not found:
            _prompt_install()
            return
        data_dir, label = found
        try:
            latest = storage.read_latest_dictation(data_dir)
        except Exception as exc:
            sublime.status_message("Yap: could not read dictation history ({})".format(exc))
            return
        if not latest:
            sublime.status_message("Yap ({}): no local dictations found yet.".format(label))
            return
        for region in reversed(list(self.view.sel())):
            self.view.replace(edit, region, latest)
        sublime.status_message("Yap: inserted last dictation ({} words).".format(len(latest.split())))


class YapSearchDictationsCommand(sublime_plugin.WindowCommand):
    def run(self):
        found = storage.resolve_data_dir()
        if not found:
            _prompt_install()
            return
        data_dir, label = found
        try:
            items = storage.read_dictations(data_dir, limit=150)
        except Exception as exc:
            sublime.status_message("Yap: could not read dictation history ({})".format(exc))
            return
        if not items:
            sublime.status_message("Yap ({}): no local dictations found yet.".format(label))
            return

        panel_items = []
        for item in items:
            first_line = item["text"].splitlines()[0][:100]
            meta = "{} words | {} | {}".format(
                item["word_count"], _format_age(item["created_at"]), label
            )
            panel_items.append([first_line, meta])

        def on_done(index):
            if index < 0:
                return
            view = self.window.active_view()
            if view is not None:
                view.run_command("yap_insert_text", {"text": items[index]["text"]})
                sublime.status_message("Yap: inserted dictation.")
            else:
                sublime.set_clipboard(items[index]["text"])
                sublime.status_message("Yap: copied dictation to clipboard.")

        self.window.show_quick_panel(panel_items, on_done)


class YapAddCustomWordCommand(sublime_plugin.WindowCommand):
    def run(self):
        found = storage.resolve_data_dir()
        if not found:
            _prompt_install()
            return
        data_dir, label = found

        selected = []
        view = self.window.active_view()
        if view is not None:
            for region in view.sel():
                if not region.empty():
                    text = storage.clean_term(view.substr(region))
                    if text:
                        selected.append(text)

        if selected:
            self._save_terms(data_dir, label, ", ".join(selected))
            return

        self.window.show_input_panel(
            "Add to Yap Custom Words ({}, separate multiple with commas):".format(label),
            "",
            lambda raw: self._save_terms(data_dir, label, raw),
            None,
            None,
        )

    def _save_terms(self, data_dir, label, raw_text):
        terms = storage.split_terms(raw_text)
        if not terms:
            sublime.status_message("Yap: enter a word or phrase up to {} characters.".format(storage.MAX_WORD_LENGTH))
            return
        try:
            if not sublime.ok_cancel_dialog(
                "Quit Yap completely before saving, then reopen it to use the new words. "
                "Add the selected terms to Yap ({})?".format(label), "Save words"
            ):
                return
            added, skipped, total = storage.add_custom_words(data_dir, terms)
        except Exception as exc:
            sublime.status_message("Yap: could not update Custom Words ({})".format(exc))
            return
        if added:
            sublime.status_message(
                "Yap ({}): added {} ({} words total).".format(label, ", ".join(added), total)
            )
        else:
            sublime.status_message(
                "Yap ({}): already in Custom Words ({}).".format(label, ", ".join(skipped))
            )


class YapManageCustomWordsCommand(sublime_plugin.WindowCommand):
    def run(self):
        found = storage.resolve_data_dir()
        if not found:
            _prompt_install()
            return
        data_dir, label = found
        try:
            words, _ = storage.read_custom_words(data_dir)
        except Exception as exc:
            sublime.status_message("Yap: could not read Custom Words ({})".format(exc))
            return
        if not words:
            sublime.status_message("Yap ({}): no Custom Words saved yet.".format(label))
            return

        panel_items = []
        for item in words:
            heard = ", ".join(item["heard"]) if item["heard"] else "Saved in {}".format(label)
            panel_items.append([item["word"], heard])

        def on_pick(index):
            if index < 0:
                return
            chosen = words[index]["word"]
            actions = [
                ["Insert '{}'".format(chosen), "Insert at cursor in active file"],
                ["Remove '{}'".format(chosen), "Delete from local Yap Custom Words"],
            ]

            def on_action(act_index):
                if act_index == 0:
                    view = self.window.active_view()
                    if view is not None:
                        view.run_command("yap_insert_text", {"text": chosen})
                elif act_index == 1:
                    try:
                        if not sublime.ok_cancel_dialog(
                            "Quit Yap completely, then reopen it after this change. Remove this word from Yap ({})?".format(label),
                            "Remove word"
                        ):
                            return
                        if storage.remove_custom_word(data_dir, chosen):
                            sublime.status_message("Yap: removed '{}' from Custom Words.".format(chosen))
                    except Exception as exc:
                        sublime.status_message("Yap: could not remove word ({})".format(exc))

            self.window.show_quick_panel(actions, on_action)

        self.window.show_quick_panel(panel_items, on_pick)


def _windows_startupinfo():
    if not sys.platform.startswith("win"):
        return None
    info = subprocess.STARTUPINFO()
    info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    info.wShowWindow = subprocess.SW_HIDE
    return info


class YapOpenAppCommand(sublime_plugin.WindowCommand):
    def run(self):
        startupinfo = _windows_startupinfo()
        if sys.platform == "darwin":
            for candidate in ("/Applications/Yap.app", "/Applications/Setapp/Yap.app"):
                if os.path.isdir(candidate):
                    subprocess.Popen(["open", candidate], startupinfo=startupinfo)
                    sublime.status_message("Yap: opened desktop app.")
                    return
            _prompt_install()
            return
        if sys.platform.startswith("win"):
            found = storage.resolve_data_dir()
            if found:
                local = os.environ.get("LOCALAPPDATA", "")
                exe = os.path.join(local, "Programs", "Yap", "Yap.exe")
                if os.path.isfile(exe):
                    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                    subprocess.Popen([exe], startupinfo=startupinfo, creationflags=creationflags)
                    sublime.status_message("Yap: opened desktop app.")
                    return
            _prompt_install()
            return
        webbrowser.open(storage.DOWNLOAD_URL)
