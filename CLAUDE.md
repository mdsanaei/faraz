# Faraz

Arabic texts (prayers, surahs, ziyarat, hadith, poems) split into meaning boxes with the Persian translation level with each line. One self-contained page, `docs/index.html`, holds the library index and every text; GitHub Pages serves `docs/` as an installable PWA.

- `texts/<id>.md` is the only place content is edited. `<id>` is the public address (`#/<id>`), so never rename one that has been published. Use `sahifa-27`, `quran-103`, `quran-2-255` for one verse, `ziyarat-ashura`, `nahj-letter-53`. The library groups by `kind`; ids starting with `sahifa-` get their own shelf, numbered from the id. When a text is read (month, night, day of the week, rite) is an entry in `ACTS` in `tools/template.html`, which draws the library section «اعمال ماه‌ها و روزها»; add every new text there that has a known time. An entry with `grid` is a rite whose texts are read together in order.
- `sources/<id>.txt` is the untouched source text; lines starting with `#` name where it came from and what it was checked against.
- `tools/mushaf.json` holds where each of the 604 pages and 30 juz begins (tanzil.net); the build uses it to show juz and page in a surah.
- `docs/` is generated. Never edit it by hand. `tools/icons.py` is run only when the icon changes.
- `python -X utf8 tools/faraz.py` verifies and builds; `... check` only verifies. It refuses to build when one word or vowel differs from the source, a line has no translation, or a listed word is not in its box.

- `python -X utf8 tools/draft.py` with no arguments explains the short way to add a text: `fetch` numbers the clauses of the source, a draft refers to them by number, `make` fills in the vocalised Arabic. Nobody retypes Arabic. `drafts/` is not in git; later corrections go straight into `texts/`.
- The guide page (`#/guide`) is the `GUIDE` object in `tools/template.html`. When a reader-facing feature is added or changed, update it in the same commit.
- `python -X utf8 tools/look.py <id> <out.png>` checks a built text in a browser at both widths.

- `بازبینی-ترجمه‌ها.md` is the one list of translations that need the owner's review, across all texts. Whenever a text is added or changed, compare the doubtful lines with published translations, settle what they settle, and add the rest there in the same commit: next free number (numbers are never reused), one decision table per item, count and date at the top updated. When the owner answers, change `texts/` and move the item to the settled table.

## Text format

```
---
title: دعا برای مرزبانان
subtitle: دعای بیست‌وهفتم صحیفهٔ سجادیه
arabic_title: (optional)
kind: quran | dua | ziyarat | nahj | khutba | hadith | poem | other
from: از + the infallible it comes from | one sentence on how that is known (required for dua, ziyarat, nahj, khutba, hadith; write «منسوب به …» or «گویندهٔ آن معلوم نیست» when that is the truth)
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
