"""Add a text without retyping any Arabic.

    python -X utf8 tools/draft.py fetch sahifa-14            source page, cross-check, numbered clauses
    python -X utf8 tools/draft.py fetch <id> <url> [<url>]   the same for any page that has the vocalised text
    python -X utf8 tools/draft.py make sahifa-14             drafts/<id>.txt -> texts/<id>.md

`fetch` saves sources/<id>.txt and prints its clauses without vowels, plus a published translation to check against.
A draft consumes the clauses in order; each line says only where it ENDS:

    title: ...                front matter, as in texts/ (source, arabic_title and credit are filled in)
    ## box title
    ! 1 = translation         through the end of clause 1, shown in red
    3 = translation           clauses 2 and 3 together
    4/كلمه = translation      up to and including that word (no vowels needed) of clause 4
    4/كلمه، = translation     the same, and put this mark after it
    5. = translation          through clause 5, replacing its last mark with this one
    * كلمه: meaning           no vowels needed; may be several words
"""
import difflib
import html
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
TENS = {20: ("بیستم", "بیست"), 30: ("سی‌ام", "سی"), 40: ("چهلم", "چهل"), 50: ("پنجاهم", "پنجاه")}


def ordinal(n):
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


def is_arabic(line):
    return len(re.findall(f"[{MARKS}]", line)) > .25 * len(line)


def tokens(text):
    text = re.sub(r"(^|\s)(وَ?) ", r"\1\2", re.sub(f"[^{CHARS}ـ]+", " ", text))
    return text.split()


def clauses(text):
    return [c.strip() for c in re.findall(r"[^،؛.:؟!]+[،؛.:؟!]*", text) if c.strip()]


def fetch(tid, urls):
    m = re.fullmatch(r"sahifa-(\d+)", tid)
    if m and not urls:
        n = int(m[1])
        urls = [f"https://www.beytoote.com/sahifa/sahifa-trans/ayati{n}.html",
                f"https://fa.wikishia.net/view/دعای_{ordinal(n).replace(' ', '_')}_صحیفه_سجادیه"]
    with ThreadPoolExecutor() as pool:
        pages = list(pool.map(page, urls))
    lines = [l.strip() for l in pages[0].splitlines()]
    arabic = [l for l in lines if is_arabic(l)]
    if not arabic:
        sys.exit(f"No vocalised Arabic at {urls[0]} {pages[0][:80] if pages[0][0] == '!' else ''}")
    heading = ""
    if arabic[0].startswith("("):
        heading = arabic.pop(0).strip("() ")
    # A paragraph number left inside the text, "7)", is the web page's, not the author's.
    text = re.sub(r"[،؛.]?\s*\(?\d+\s*\)\s*", ". ", "\n".join(arabic)).lstrip(". ")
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
        # Vowels are compared only on words the other site did not damage by its Persian ی and ک.
        for tag, i, j, k, l in ops:
            for x, y in zip(base[i:j], other[k:l]) if tag == "equal" else ():
                if x != y and not re.search("[یک]", y):
                    print(f"   vowels: source '{x}' / there '{y}'")
        notes.append(f"{host} ({len(diffs)} wording differences)")
    path = ROOT / "sources" / f"{tid}.txt"
    path.write_text(f"# source: {urls[0]}\n# cross-checked {date.today()}: {', '.join(notes) or 'not yet'}\n"
                    + (f"# heading: {heading}\n" if heading else "") + text + "\n", encoding="utf-8", newline="\n")
    print(f"saved {path.relative_to(ROOT)}; heading: {bare(heading)}\n")
    for i, c in enumerate(clauses(text), 1):
        print(i, bare(c))
    # Everything from the site's own "latest news" list on is noise.
    lines = lines[:next((i for i, l in enumerate(lines) if l.startswith("تازه های")), None)]
    fa = [l for l in lines if not is_arabic(l) and len(l) > 60 and "ترجمه:" not in l]
    print("\n" + "\n".join(fa)[:12000])


def make(tid):
    source = read(ROOT / "sources" / f"{tid}.txt")
    heading = "".join(re.findall(r"^# heading: (.*)", source, re.M))
    parts = clauses("\n".join(l for l in source.splitlines() if not l.startswith("#")))
    # words[i] = (clause number, word with its own punctuation)
    stream = [(n, w) for n, c in enumerate(parts, 1) for w in c.split()]
    pos, head, body, box, errors = 0, [], [], "", []
    for no, raw in enumerate(read(ROOT / "drafts" / f"{tid}.txt").splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        m = re.match(r"(! )?(\d+)(?:/([^\s=،؛.:؟]+))?([،؛.:؟]?)\s*=\s*(.+)", line)
        if m:
            red, n, word, mark, fa = m[1] or "", int(m[2]), m[3], m[4], m[5]
            hits = [i for i in range(pos, len(stream)) if stream[i][0] == n
                    and (not word or re.sub("[،؛.:؟!]", "", bare(stream[i][1])) == bare(word))]
            if not hits:
                sys.exit(f"draft line {no}: '{raw[:40]}' ends before the text already used, or the word is not in clause {n}")
            end = hits[0] if word else hits[-1]
            ar = " ".join(w for _, w in stream[pos:end + 1])
            pos = end + 1
            if mark:
                ar = ar.rstrip("،؛.:؟! ") + mark
            box += " " + ar
            body += [f"{red}{ar}", f"= {fa}", ""]
        elif line.startswith("## "):
            box = ""
            body += [line, ""]
        elif line.startswith("* "):
            word, _, gloss = line[2:].partition(":")
            pattern = r"\s+".join("".join(f"{'[' + v + ']' if v else re.escape(c)}[{MARKS}ـ]*" for c in w
                                  for v in [{"ا": "اأإآٱ", "ي": "يىی", "ك": "كک"}.get(c)]) for w in bare(word).split())
            hit = re.search(f"(?<![{CHARS}]){PREFIX}({pattern})(?![{CHARS}])", box)
            if hit:
                body.append(f"* {hit[1]}: {gloss.strip()}")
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
    text = re.sub(r"\n(\* .*)\n(## )", r"\n\1\n\n\2", text)
    (ROOT / "texts" / f"{tid}.md").write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote texts/{tid}.md")


if __name__ == "__main__":
    command, tid, *rest = sys.argv[1:] or sys.exit(__doc__)
    fetch(tid, rest) if command == "fetch" else make(tid)
