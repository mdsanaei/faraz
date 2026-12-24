# Faraz

Arabic texts (prayers, surahs, ziyarat, hadith, poems) split into meaning boxes with the Persian translation level with each line. One self-contained page, `docs/index.html`, holds the library index and every text; GitHub Pages serves `docs/` as an installable PWA.

- `texts/<id>.md` is the only place content is edited. `<id>` is the public address (`#/<id>`), so never rename one that has been published. Use `sahifa-27`, `quran-103`, `ziyarat-ashura`.
- `sources/<id>.txt` is the untouched source text; lines starting with `#` name where it came from and what it was checked against.
- `docs/` is generated. Never edit it by hand. `tools/icons.py` is run only when the icon changes.
- `python -X utf8 tools/faraz.py` verifies and builds; `... check` only verifies. It refuses to build when one word or vowel differs from the source, a line has no translation, or a listed word is not in its box.

- `python -X utf8 tools/draft.py` with no arguments explains the short way to add a text: `fetch` numbers the clauses of the source, a draft refers to them by number, `make` fills in the vocalised Arabic. Nobody retypes Arabic. `drafts/` is not in git; later corrections go straight into `texts/`.
- `python -X utf8 tools/look.py <id> <out.png>` checks a built text in a browser at both widths.

## Text format

```
---
title: دعا برای مرزبانان
subtitle: دعای بیست‌وهفتم صحیفهٔ سجادیه
arabic_title: (optional)
kind: quran | dua | ziyarat | khutba | hadith | poem | other
source: sources/<id>.txt
credit: where the text came from, who translated it, whether it was reviewed
---

## title of the box
! opening line repeated from box to box, shown in red (salawat, basmala)
= its translation

Arabic line
= its translation

* word exactly as written in the line, without an attached وَ فَ بِ لِ كَ: its meaning
```

In Quranic text a verse ends with its number in parentheses, `(۳)`, and no comma or full stop may be added: the line breaks do that work. A verse may be split over several lines.
