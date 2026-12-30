# Faraz

Arabic texts (prayers, surahs, ziyarat, hadith, poems) split into meaning boxes with the Persian translation level with each line. One self-contained page, `docs/index.html`, holds the library index and every text; GitHub Pages serves `docs/` as an installable PWA.

- `texts/<id>.md` is the only place content is edited. `<id>` is the public address (`#/<id>`), so never rename one that has been published. Use `sahifa-27`, `quran-103`, `quran-2-255` for one verse, `ziyarat-ashura`, `nahj-letter-53`. The library groups by `kind`; ids starting with `sahifa-` get their own shelf, numbered from the id. When a text is read (month, night, day of the week, rite) is an entry in `ACTS` in `tools/template.html`, which draws the library section «اعمال ماه‌ها و روزها»; add every new text there that has a known time. An entry with `grid` is a rite whose texts are read together in order.
- `sources/<id>.txt` is the untouched source text; lines starting with `#` name where it came from and what it was checked against.
- `tools/mushaf.json` holds where each of the 604 pages and 30 juz begins (tanzil.net); the build uses it to show juz and page in a surah.
- `docs/` is generated. Never edit it by hand. `tools/icons.py` is run only when the icon changes.
- `python -X utf8 tools/faraz.py` verifies and builds; `... check` only verifies. It refuses to build when one word or vowel differs from the source, a line has no translation, or a listed word is not in its box.

- New work goes to a new session when that suits it better (asked for by the owner on 2026-12-29): when he gives a job of its own, such as adding a prayer or a surah, and the present session is long or has been about something else, start a new session for it at once with a complete brief (the texts, the files, the steps in the `faraz` skill, what done looks like) instead of doing it here, and tell him in one line with its link. This rule is his standing request, so do not ask first. Work stays in the present session when it continues or corrects what was just done here, when a few tool calls settle it, or when the session is still short and fresh. Two sessions never edit the same files at once: the shared ones are `words/*.md`, `tools/template.html`, `بازبینی-ترجمه‌ها.md` and `docs/`, so either one session follows the other, or each works in its own worktree and `docs/` is built again after the merge.

- `python -X utf8 tools/draft.py` with no arguments explains the short way to add a text: `fetch` numbers the clauses of the source, a draft refers to them by number, `make` fills in the vocalised Arabic. Nobody retypes Arabic. `drafts/` is not in git; later corrections go straight into `texts/`.
- `python -X utf8 tools/refine.py` with no arguments explains how to divide a text again, mark its smaller units and give its words levels without retyping Arabic. For a surah `show` also prints the sections of Tafsir al-Mizan (`tools/mizan.json`): no box crosses the boundary of a section unless its reason is written in `credit`.
- The guide page (`#/guide`) is the `GUIDE` object in `tools/template.html`. When a reader-facing feature is added or changed, update it in the same commit.
- `python -X utf8 tools/look.py <id> <out.png>` checks a built text in a browser at both widths.
- `python -X utf8 tools/offline.py` checks that the built app opens with no connection or a half-open one, after a download that broke off, and that a new version arrives; run it when `tools/sw.js` or the copy code in the template changes. The saved copy always opens first, never the network: on a half-open connection the page starts to arrive and never ends.

- `بازبینی-ترجمه‌ها.md` is the one list of translations that need the owner's review, across all texts. Whenever a text is added or changed, compare the doubtful lines with published translations, settle what they settle, and add the rest there in the same commit: next free number (numbers are never reused), one decision table per item, count and date at the top updated. When the owner answers, change `texts/` and move the item to the settled table.

- Translation sources and terms: for Quranic text the translation of Bahrampour is a main source; compare every verse with it (`draft.py fetch` saves it to `drafts/<id>.fa.txt`; every digital copy found is cut at about 250 characters, so for a long verse the file adds Fooladvand's; also https://tanzil.net/#trans/fa.bahrampour/17:15), next to Makarem, Fooladvand and Ansarian, and copy no sentence from any of them. Where ours departs from it in meaning, there must be a reason. «رسول» is a term and is never translated: رسول, رسول خدا, رسولان (also for رسل and مرسلین), while نبی is پیامبر and نبی مرسل is «پیامبری مرسل». The exceptions are the angels of death in 6:61 and «فرستاده شده‌ایم» in 36:14 and 36:16, where it is the plain word.

- Other fixed terms (agreed 2026-12-28): تقوا, متقین, «تقوا پیشه کنید» (تقوای خدا را پیشه کنید), but پروا where the object is not God (36:45); «آیه/آیات» for what is revealed, recited or expounded and «نشانه» for creation and miracles; «غیب», but بالغيب is «در نهان»; «ولیّ» for God and the infallibles and «اولیا» for the friends of God, otherwise سرپرست or دوست by context. Rare terms carry their meaning in parentheses, term first: ملکوت (فرمانروایی), حنیف (حق‌گرا), فاسق (نافرمان), فسق (نافرمانی), اولی‌الامر (صاحبان امر), and «ولیّ (سرپرست)» as a name of God. Unchanged: سکینه is آرامش, شهید is گواه, ذکر is یاد, یادآوری or پند by context.

- Prostration: `sajda` in `tools/mushaf.json` holds, for each surah, the verse, whether it is obligatory by Shia law (32:15, 41:37, 53:62, 96:19; every other one is recommended) and the words with a line over them in the printed Medina mushaf (look at the page picture: files.quran.app/hafs/madani/width_1024/page<nnn>.png). The build refuses a surah that has ۩ but no entry. In 41 the sign stands at verse 38, as in the source, and the label at 37.

- Pause signs have no width in the font: `stops` in `tools/template.html` gives each one its room and keeps it on the row of its word; `look.py` checks both.

- Reading settings are the panel behind the gear button in the bar (`choice` in `tools/template.html`): translation on, on tap or off; words; vowel signs full or simple; the page-turn line on or off (off by default, surahs only; hidden marks stay in the document because `heading` reads the page from them); size. `lighten` draws the simple signs from the full text at display time, so sources and `texts/` always keep every sign; it must leave each word with only one possible reading.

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

~
(a line of its own before an Arabic line: a smaller unit of meaning begins here inside the box. Use it where the speaker, the scene or the argument turns; two to four units in a box, none in a short box that is one picture)

* word exactly as written in the line, without an attached وَ فَ بِ لِ كَ: its meaning
*1 a rare word, written the same way: its meaning
```

Word levels: a text with `words: all` or `words: <group>` in its head shows the reader a choice of کم (only `*1`), متوسط (`*1` and `*`, the default) and زیاد (also the words of `words.md`, with their root). `words.md` holds each frequent form once, `root | form=meaning | form`; a meaning written in the box wins over it, so a word used in an unusual sense gets its own `*` line. Forms are matched without vowels unless the entry itself has vowels, which is how look-alikes are told apart (`كَفُورًا` and `كُفُورًا`); a vowelled entry without a vowel on its last letter covers every case ending and spelling of that form. `words/<group>.md` has the same shape and holds the forms of one family of texts; it comes before `words.md`; the surahs share the group `quran`. A box may still override both.

In Quranic text a verse ends with its number in parentheses, `(۳)`, and no comma or full stop may be added: the line breaks do that work. A verse may be split over several lines.
