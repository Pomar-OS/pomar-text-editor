[🇧🇷 Português](README.md) · 🇺🇸 English

# Pomar Text Editor

Plain and rich text like TextEdit: opens and saves .txt, .rtf, .odt, .docx and .html.

Part of **[Pomar OS](https://github.com/Pomar-OS/pomar-os)**, which brings the Mac way of working to any computer running Ubuntu 24.04, especially old Macs. Development happens in `pomar-os`; this repository is a copy synced on every release, for anyone who wants to study or reuse just this program. The interface is in Brazilian Portuguese (in Pomar OS this app is called **Editor de Texto**).

![Text Editor](https://raw.githubusercontent.com/Pomar-OS/pomar-os/main/docs/imagens/editor-de-texto.webp)

## What it does

- Rich or plain text, with Make Plain Text / Make Rich Text (⇧⌘T)
- Opens and saves .txt (keeping the encoding), .html, .odt, .docx and .rtf; LibreOffice converts without opening a window
- Format bar: styles, font, size, colors, bold, italic, underline, alignment, line spacing and lists
- Ruler (⌘R) with draggable indents and a Fonts panel (⌘T)
- Find and Replace (⌘F, ⌥⌘F) with every match highlighted
- Portuguese spell checking as you type, with suggestions on right-click
- Word count, Wrap to Page, Open Recent, tabs, Print and Export as PDF

## Shortcuts

| Shortcut | What it does |
|---|---|
| ⇧⌘T | plain / rich text |
| ⌘T | fonts |
| ⌘R | ruler |
| ⌘F / ⌥⌘F | find / replace |
| ⌘B / ⌘I / ⌘U | bold / italic / underline |
| ⇧⌘W | wrap to page |
| ⌘P | print |

## Use

The easiest way is to install the whole of Pomar OS: see the [install guide](https://github.com/Pomar-OS/pomar-os/blob/main/docs/INSTALL.en.md).

To study or run just this program on Ubuntu 24.04 with KDE Plasma 5, the code is in `src/` (with `src/comum/`, the library shared by the apps). Dependencies for each app are listed in step `75-macos.sh` of pomar-os.

The names shown on screen come from the brand package (`src/comum/marca.py`).

## Tests

The `teste_*.py` files run headless (`QT_QPA_PLATFORM=offscreen`) with fake data and services.

## License and authors

GPL-3.0. Created by **Alan Grossi** and **Claude** (Anthropic), 2026.

