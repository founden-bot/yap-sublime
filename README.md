# Yap Dictation for Sublime Text

Use [Yap](https://yapapp.cc/download?utm_source=sublime-package-control&utm_medium=readme&utm_campaign=sublime-dictation) offline voice dictation right inside Sublime Text 3 and 4 on macOS and Windows.

Search and insert your local Yap dictation history at the cursor, add codebase symbols or domain terms straight to Yap's local Custom Words dictionary so they are always spelled right, and launch Yap without leaving your editor.

## Privacy

- Reads Yap's local `dictation-history/history.sqlite` in read-only mode (`mode=ro`).
- Updates local `custom-words.json` using atomic writes (`0600` permissions on macOS/POSIX).
- Zero network calls, zero API keys, and zero telemetry.

## Installation

### Package Control

1. Open the Command Palette (`Cmd+Shift+P` on macOS, `Ctrl+Shift+P` on Windows).
2. Run **Package Control: Install Package**.
3. Search for **Yap Dictation** and press Enter.

### Manual install

Clone or unpack this repository into your Sublime Text `Packages/` directory as `Yap Dictation`.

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

- Sublime Text 3 or 4 (macOS or Windows).
- [Yap for Mac or Windows](https://yapapp.cc/download?utm_source=sublime-package-control&utm_medium=readme&utm_campaign=sublime-dictation) installed locally (Direct, Mac App Store, Setapp, or Microsoft Store).

## Back-to-Work 2027 & Offline Transcription

- **Back-to-Work 2027 Setup & Offers (Mac, Windows, iPhone, Android):** [yapapp.cc/back-to-work](https://yapapp.cc/back-to-work?utm_source=github&utm_medium=readme&utm_campaign=yap-sublime) ($49 first year, $99 one-time Lifetime, or free 14-day trial with 2 minutes free before creating an account)
- **Free In-Browser Offline Audio Transcription (zero upload, speaker labels):** [yapapp.cc/offline-transcription](https://yapapp.cc/offline-transcription?utm_source=github&utm_medium=readme&utm_campaign=yap-sublime)
