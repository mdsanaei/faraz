"""Add a text without retyping any Arabic.

    python -X utf8 tools/draft.py fetch sahifa-14            source page, cross-check, numbered clauses
    python -X utf8 tools/draft.py fetch quran-36             a surah (Tanzil text, checked against quran.com)
    python -X utf8 tools/draft.py fetch <id> <url> [<url>]   the same for any page that has the vocalised text
    python -X utf8 tools/draft.py make sahifa-14             drafts/<id>.txt -> texts/<id>.md

`fetch` saves sources/<id>.txt and prints its clauses without vowels. A published translation, when the page has
one, goes to drafts/<id>.fa.txt to check against. A url may end in "#first words...last words" (no vowels) to take
one part of a long page. In a surah a clause is a verse, and 0 is the basmala.
A draft consumes the clauses in order; each line says only where it ENDS:

    title: ...                front matter, as in texts/ (source, arabic_title and credit are filled in)
    ## box title
    ! 1 = translation         through the end of clause 1, shown in red
    3 = translation           clauses 2 and 3 together
    4/كلمه = translation      up to and including that word (no vowels needed) of clause 4
    4/كلمه، = translation     the same, and put this mark after it
    4/كلمه*2 = translation    up to its second occurrence, counted from where the last line ended
    5. = translation          through clause 5, replacing its last mark with this one
    * كلمه: meaning           no vowels needed; may be several words
    *1 كلمه: meaning          a rare word
    ~                         a smaller unit begins inside the box
"""
import difflib
import html
import json
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from faraz import CHARS, PREFIX, ROOT, read

MARKS = "\u064b-\u065f\u0670\u06d6-\u06ed"
ONES = "اول دوم سوم چهارم پنجم ششم هفتم هشتم نهم دهم یازدهم دوازدهم سیزدهم چهاردهم پانزدهم شانزدهم هفدهم هجدهم نوزدهم".split()
TENS = {20: ("بیستم", "بیست"), 30: ("سی‌ام", "سی"), 40: ("چهلم", "چهل"), 50: ("پنجاهم", "پنجاه"),
        60: ("شصتم", "شصت"), 70: ("هفتادم", "هفتاد"), 80: ("هشتادم", "هشتاد"), 90: ("نودم", "نود")}


def ordinal(n):
    if n >= 100:
        return f"صد و {ordinal(n - 100)}" if n > 100 else "صدم"
    if n < 20:
        return ONES[n - 1]
    last, stem = TENS[n // 10 * 10]
    return f"{stem} و {ONES[n % 10 - 1]}" if n % 10 else last


def bare(s):
    s = re.sub(f"[{MARKS}ـ]", "", s)
    return s.translate(str.maketrans("أإآٱىیک", "ااااييك"))


def page(url):
    req = urllib.request.Request(urllib.parse.quote(url, safe=":/%?=&"), headers={"User-Agent": "Mozilla/5.0"})
    try:
        t = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace")
    except OSError as e:
        return f"!{e}"
    t = re.sub(r"(?s)<(script|style).*?</\1>", "", t)
    t = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<(br|/p|/div|/td|/tr|/li|/h\d)[^>]*>", "\n", t)))
    return unicodedata.normalize("NFC", re.sub(r"[ \t\xa0]+", " ", re.sub("[\u200e\u200f\u00ad]", "", t)))


def arabic_letters(t):
    """Undo Persian keyboards: ک and ی, and a final ى that is really a ya."""
    t = re.sub(f"ی(?![{MARKS}{CHARS}])", lambda m: "ى" if t[m.start() - 1] == "\u064e" else "ي", t.replace("ک", "ك"))
    t = t.replace("ی", "ي")
    return re.sub("(?<=\u0650)ى(?!\u0670)|(?<=\u0650\u0651)ى(?!\u0670)|(?<=\u0651\u0650)ى(?!\u0670)|ى(?=[\u064b-\u0652])", "ي", t)


def is_arabic(line):
    return len(re.findall(f"[{MARKS}]", line)) > .25 * len(line)


def tokens(text):
    text = re.sub(r"(^|\s)(وَ?) ", r"\1\2", re.sub(f"[^{CHARS}ـ]+", " ", text))
    return text.split()


def clauses(text):
    return [c.strip() for c in re.findall(r"[^،؛.:؟!\n]+[،؛.:؟!]*", text) if c.strip(" ،؛.:؟!")]


def tidy(text, others):
    """Undo typing slips of web pages. Letters and vowels stay; words are separated only where another page separates them."""
    text = re.sub(r" +([،؛.:؟!﴾])", r"\1", text.replace("ـ", "")).replace("﴿ ", "﴿")
    text = re.sub(r"(^|\s)وَ (?=[\u0621-\u064a])", r"\1وَ", text, flags=re.M)
    pairs, singles, split = set(), set(), []
    for o in others:
        b = [bare(w) for w in o]
        pairs.update(zip(b, b[1:]))
        singles.update(b)
    def cut(m):
        w = m[0]
        for n in (2, 3):
            head = re.match(f"(?:[\u0621-\u064a][{MARKS}]*){{{n}}}", w)
            if head and bare(w) not in singles and (bare(head[0]), bare(w[head.end():])) in pairs:
                split.append(bare(w))
                return head[0] + " " + w[head.end():]
        return w
    return re.sub(f"[{CHARS}]+", cut, text), split


def section(text, ends):
    """The part of a long page from the first to the last given words, written without vowels: "سلام الله الكامل...كشف كربتي"."""
    first, last = ("".join(r"[\s،؛.]+" if c == " " else f"[{ {'ا': 'اأإآ', 'ي': 'يى'}.get(c, c) }][{MARKS}\u200c]*" for c in e.strip()) for e in ends.split("..."))
    text = "\n".join(arabic_letters(l) for l in text.splitlines())
    m = re.search(first + ".*?" + last, text, re.S)
    return m[0] if m else ""


def surah(tid, n, only=0):
    """A whole surah, or the one verse `only` of it."""
    def get(url):
        return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=25).read())
    def norm(t):
        return unicodedata.normalize("NFC", t.replace("\ufeff", "")).strip()
    with ThreadPoolExecutor() as pool:
        a, b, published, whole = pool.map(get, [f"https://api.alquran.cloud/v1/surah/{n}/quran-simple",
                              f"https://api.quran.com/api/v4/quran/verses/imlaei?chapter_number={n}",
                              f"https://api.alquran.cloud/v1/surah/{n}/fa.bahrampour",
                              f"https://api.alquran.cloud/v1/surah/{n}/fa.fooladvand"])
    verses = [norm(v["text"]) for v in a["data"]["ayahs"]]
    other = [norm(v["text_imlaei"]) for v in b["verses"]]
    basmala = ""
    if n not in (1, 9):
        basmala, verses[0] = " ".join(verses[0].split()[:4]), " ".join(verses[0].split()[4:])
        assert bare(basmala) == "بسم الله الرحمن الرحيم", basmala
    # quran.com also writes the assimilation signs of tajwid (a shadda on the first letter, no sukun on a silent nun).
    def plain(t):
        t = re.sub(r"[\u06d6-\u06ed]", "", t).replace("\u0652", "")
        return [re.sub(r"^(.)([\u064b-\u0650\u0670]*)\u0651", r"\1\2", w) for w in t.split()]
    wording = sum([bare(w) for w in plain(x)] != [bare(w) for w in plain(y)] for x, y in zip(verses, other))
    vowels = [(i, u, v) for i, (x, y) in enumerate(zip(verses, other), 1) for u, v in zip(plain(x), plain(y)) if u != v]
    if only:
        assert not [v for v in vowels if v[0] == only] and bare(verses[only - 1]).split() == bare(" ".join(plain(other[only - 1]))).split(), "differs on quran.com"
        basmala, wording = "", 0
    print(f"cross-check quran.com: {len(verses)} verses, there {len(other)}; {wording} with a wording difference; {len(vowels)} vowel differences")
    for v in vowels[:12]:
        print("  ", *v)
    fa = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
    text = "\n".join([basmala] * bool(basmala) + [f"{v} ({str(i).translate(fa)})" for i, v in enumerate(verses, 1) if only in (0, i)])
    (ROOT / "sources" / f"{tid}.txt").write_text(
        f"# source: https://tanzil.net/ (Simple text, through api.alquran.cloud)\n# cross-checked {date.today()}: quran.com ({wording} wording differences)\n{text}\n",
        encoding="utf-8", newline="\n")
    # Bahrampour's translation is a main source for judging ours: compare every verse with it, copy none of its sentences.
    (ROOT / "drafts").mkdir(exist_ok=True)
    # Every digital copy of it is cut at about 250 characters, so a long verse is followed by the whole of Fooladvand's.
    lines, cut = [], []
    for i, (v, w) in enumerate(zip(published["data"]["ayahs"], whole["data"]["ayahs"]), 1):
        if only in (0, i):
            lines.append(f"{i} {v['text']}")
            if len(v["text"]) >= 240:
                cut.append(i)
                lines.append(f"{i} [cut above; Fooladvand:] {w['text']}")
    (ROOT / "drafts" / f"{tid}.fa.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"Bahrampour's translation, to compare with: drafts/{tid}.fa.txt" + (f"; cut in the source, so Fooladvand is added: {cut}" if cut else ""))
    for i, v in enumerate(verses, 1):
        if only in (0, i):
            print(1 if only else i, " ".join(bare(v).split()))


def numbered(tid, text):
    """[(clause number, clause)]; a surah is counted by verse, with the basmala as 0."""
    if tid.startswith("quran-"):
        lines = [l for l in text.splitlines() if l.strip()]
        return list(enumerate(lines, 1 if re.search(r"\d\)$", lines[0]) else 0))
    return list(enumerate(clauses(text), 1))


def fetch(tid, urls):
    m = re.fullmatch(r"quran-(\d+)(?:-(\d+))?", tid)
    if m:
        return surah(tid, int(m[1]), int(m[2] or 0))
    m = re.fullmatch(r"sahifa-(\d+)", tid)
    if m and not urls:
        n = int(m[1])
        urls = [f"https://www.beytoote.com/sahifa/sahifa-trans/ayati{n}.html",
                f"https://fa.wikishia.net/view/دعای_{ordinal(n).replace(' ', '_')}_صحیفه_سجادیه"]
    with ThreadPoolExecutor() as pool:
        pages = list(pool.map(lambda u: page(u.split("#")[0]), urls))
    pages = [section(p, u.split("#")[1]) if "#" in u else p for u, p in zip(urls, pages)]
    lines = [l.strip() for l in pages[0].splitlines()]
    arabic = [arabic_letters(l) for l in lines if is_arabic(l)]
    if not arabic:
        sys.exit(f"No vocalised Arabic at {urls[0]} {pages[0][:80] if pages[0][:1] == '!' else ''}")
    heading = ""
    if arabic[0].startswith("("):
        heading = arabic.pop(0).strip("() ")
    # A paragraph number left inside the text, "7)", is the web page's, not the author's.
    text = re.sub(r"[،؛.]?\s*\(?\d+\s*\)\s*", ". ", "\n".join(arabic)).lstrip(". ")
    text, split = tidy(text, [tokens(" ".join(l for l in p.splitlines() if is_arabic(l))) for p in pages[1:]])
    if split:
        print("separated:", *split)
    base = tokens(text)
    notes = []
    for url, p in zip(urls[1:], pages[1:]):
        other = tokens(" ".join(l for l in p.splitlines() if is_arabic(l)))
        a, b = [bare(w) for w in base], [bare(w) for w in other]
        start = next((i for i in range(len(b)) if b[i:i + 3] == a[:3]), None)
        host = urllib.parse.urlparse(url).netloc
        if start is None:
            print(f"cross-check {host}: the text was not found there")
            continue
        b, other = b[start:start + len(a) + 40], other[start:start + len(a) + 40]
        ops = [o for o in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()]
        if ops[-1][0] == "insert":
            ops.pop()
        diffs = [o for o in ops if o[0] != "equal"]
        print(f"cross-check {host}: {len(a)} words, {len(diffs)} wording differences")
        for _, i, j, k, l in diffs:
            print(f"   source '{' '.join(base[max(0, i - 1):j])[:80]}' / there '{' '.join(other[k:l])[:80]}'")
        shown = 0
        # Vowels are compared only on words the other site did not damage by its Persian ی and ک.
        for tag, i, j, k, l in ops:
            for x, y in zip(base[i:j], other[k:l]) if tag == "equal" else ():
                if x != y and not re.search("[یک]", y) and (shown := shown + 1) < 12:
                    print(f"   vowels: source '{x}' / there '{y}'")
        notes.append(f"{host} ({len(diffs)} wording differences)")
    path = ROOT / "sources" / f"{tid}.txt"
    path.write_text(f"# source: {urls[0].split('#')[0]}\n# cross-checked {date.today()}: {', '.join(notes) or 'not yet'}\n"
                    + (f"# corrected: words written together were separated as on the other page: {'، '.join(split)}\n" if split else "")
                    + (f"# heading: {heading}\n" if heading else "") + text + "\n", encoding="utf-8", newline="\n")
    print(f"saved {path.relative_to(ROOT)}; heading: {bare(heading)}\n")
    for i, c in numbered(tid, text):
        print(i, bare(c))
    # Everything from the site's own "latest news" list on is noise.
    lines = lines[:next((i for i, l in enumerate(lines) if l.startswith("تازه های")), None)]
    fa = [l for l in lines if not is_arabic(l) and len(l) > 60 and "ترجمه:" not in l]
    if fa:
        (ROOT / "drafts").mkdir(exist_ok=True)
        (ROOT / "drafts" / f"{tid}.fa.txt").write_text("\n".join(fa), encoding="utf-8")


def make(tid):
    source = read(ROOT / "sources" / f"{tid}.txt")
    heading = "".join(re.findall(r"^# heading: (.*)", source, re.M))
    parts = numbered(tid, "\n".join(l for l in source.splitlines() if not l.startswith("#")))
    # words[i] = (clause number, word with its own punctuation)
    stream = [(n, w) for n, c in parts for w in c.split()]
    pos, head, body, box, errors = 0, [], [], "", []
    for no, raw in enumerate(read(ROOT / "drafts" / f"{tid}.txt").splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        m = re.match(r"(! )?(\d+)(?:/([^\s=،؛.:؟!*]+)(?:\*(\d))?)?([،؛.:؟!]?)\s*=\s*(.+)", line)
        if m:
            red, n, word, nth, mark, fa = m[1] or "", int(m[2]), m[3], int(m[4] or 1), m[5], m[6]
            hits = [i for i in range(pos, len(stream)) if stream[i][0] == n
                    and (not word or re.sub("[،؛.:؟!()]", "", bare(stream[i][1])) == bare(word))]
            if len(hits) < nth:
                sys.exit(f"draft line {no}: '{raw[:40]}' ends before the text already used, or the word is not in clause {n}")
            end = hits[nth - 1] if word else hits[-1]
            # A pause sign or a verse number belongs to the word before it.
            while end + 1 < len(stream) and re.fullmatch(f"[{MARKS}]+|\\([۰-۹]+\\)", stream[end + 1][1]):
                end += 1
            ar = " ".join(w for _, w in stream[pos:end + 1])
            pos = end + 1
            if mark:
                ar = ar.rstrip("،؛.:؟! ") + mark
            box += " " + ar
            body += [f"{red}{ar}", f"= {fa}", ""]
        elif line.startswith("## "):
            box = ""
            body += [line, ""]
        elif line == "~":
            body += ["~", ""]
        elif line.startswith(("* ", "*1 ")):
            star, _, line = line.partition(" ")
            word, _, gloss = line.partition(":")
            pattern = r"\s+".join("".join(f"{'[' + v + ']' if v else re.escape(c)}[{MARKS}ـ]*" for c in w
                                  for v in [{"ا": "اأإآٱ", "ي": "يىی", "ك": "كک"}.get(c)]) for w in bare(word).split())
            hit = re.search(f"(?<![{CHARS}]){PREFIX}({pattern})(?![{CHARS}])", box)
            if hit:
                body.append(f"{star} {hit[1]}: {gloss.strip()}")
            else:
                errors.append(f"draft line {no}: '{word}' is not in its box")
        elif not body:
            head.append(line)
        else:
            errors.append(f"draft line {no}: not understood: {raw[:50]}")
    if pos < len(stream):
        errors.append(f"clauses from {stream[pos][0]} on are not used")
    if errors:
        sys.exit("\n".join(errors))
    site = urllib.parse.urlparse(re.search(r"# source: (\S+)", source)[1]).netloc.removeprefix("www.")
    checked = [h.split(" (")[0] for h in re.search(r"# cross-checked \S+: (.*)", source)[1].split(", ") if h != "not yet"]
    defaults = {"kind": "dua", "arabic_title": heading, "source": f"sources/{tid}.txt",
                "credit": f"متن عربی از {site}" + (f"، مقابله‌شده با {' و '.join(checked)}" if checked else "")
                + ". ترجمه، عنوان‌ها و معنی واژه‌ها کار هوش مصنوعی (Claude) است و بازبینی کارشناسی نشده است."}
    given = {l.split(":")[0] for l in head}
    head += [f"{k}: {v}" for k, v in defaults.items() if k not in given and v]
    text = "---\n" + "\n".join(head) + "\n---\n\n" + "\n".join(body) + "\n"
    text = re.sub(r"\n(\*1? .*)\n(## )", r"\n\1\n\n\2", text)
    (ROOT / "texts" / f"{tid}.md").write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote texts/{tid}.md")


if __name__ == "__main__":
    command, tid, *rest = sys.argv[1:] or sys.exit(__doc__)
    fetch(tid, rest) if command == "fetch" else make(tid)
