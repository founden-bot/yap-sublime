# Yap Dictation for Sublime Text

Use [Yap](https://yapapp.cc/download?utm_source=sublime-package-control&utm_medium=readme&utm_campaign=sublime-dictation) offline voice dictation right inside Sublime Text 4 on macOS and Windows.

Search and insert your local Yap dictation history at the cursor, add codebase symbols or domain terms straight to Yap's local Custom Words dictionary to help it spell them correctly, and launch Yap without leaving your editor.

## Privacy

- Reads Yap's local `dictation-history/history.sqlite` in read-only mode (`mode=ro`).
- Updates local `custom-words.json` using atomic writes (`0600` permissions on macOS/POSIX).
- Zero network calls, zero API keys, and zero telemetry.

## Installation

Open **Preferences → Browse Packages**. Unpack this repository into a folder called `Yap Dictation` there and restart Sublime Text. Keep `.python-version` in the folder to enable read-only History. If updating, replace the previous package instead of adding a second copy.

Open Yap and complete setup. The plugin is free. Continued dictation after the free period requires [paid access](https://yapapp.cc/pricing?utm_source=sublime-package-control&utm_medium=readme&utm_campaign=sublime-dictation). Enable History in Yap, dictate a sentence and try **Insert Last Dictation** in the Command Palette.

Quit Yap completely before adding or removing words. Reopen it afterward to use your changes. Version 1.0.1 preserves declined suggestions and extra fields in the Words file and refuses to replace an unreadable file.

## Commands (Command Palette)

- **Yap: Insert Last Dictation**: inserts your most recent local Yap dictation at the active cursor(s).
- **Yap: Search & Insert Dictation History**: fuzzy-search your local Yap dictations and insert the selected entry.
- **Yap: Add Selected Word to Custom Words**: adds the selected identifier, symbol, or term (or prompts for input) to Yap's local Custom Words list.
- **Yap: Manage Custom Words**: browse, insert, or remove entries in Yap's local Custom Words list.
- **Yap: Open Yap Desktop App**: opens Yap (Direct, Mac App Store, Setapp, or Windows) or opens the download page if not installed.

## Optional Key Bindings

This package does not register default key bindings so it never conflicts with your existing shortcuts. To bind commands yourself, open **Preferences: Key Bindings** and add entries like:

```json
[
  { "keys": ["ctrl+alt+y"], "command": "yap_insert_last_dictation" },
  { "keys": ["ctrl+alt+shift+y"], "command": "yap_search_dictations" },
  { "keys": ["ctrl+alt+w"], "command": "yap_add_custom_word" }
]
```

## Requirements

- Sublime Text 4 on macOS or Windows. On older builds, Words commands can still work, but History requires a newer Python runtime.
- [Yap for Mac or Windows](https://yapapp.cc/download?utm_source=sublime-package-control&utm_medium=readme&utm_campaign=sublime-dictation) installed locally (Direct, Mac App Store, Setapp, or Microsoft Store).


## More from Yap

[Setup and current offers](https://yapapp.cc/back-to-work?utm_source=github&utm_medium=readme&utm_campaign=yap-sublime) · [Transcribe an audio file in your browser](https://yapapp.cc/offline-transcription?utm_source=github&utm_medium=readme&utm_campaign=yap-sublime)
