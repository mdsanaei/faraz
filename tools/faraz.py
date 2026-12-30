"""Verify every text in texts/ against its source and build the single-page app in docs/.

    python -X utf8 tools/faraz.py          verify + build
    python -X utf8 tools/faraz.py check    verify only; ids after it limit it to those texts

Format of texts/<id>.md is described in CLAUDE.md. Console output is English on purpose.
"""
import base64
import bisect
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = Path(__file__).resolve().parent
KINDS = {"quran": "سوره‌های قرآن", "dua": "دعاها", "ziyarat": "زیارت‌ها", "nahj": "نهج‌البلاغه", "khutba": "خطبه‌ها",
         "hadith": "حدیث‌ها", "poem": "شعرها", "other": "متن‌های دیگر"}
REQUIRED = ("title", "subtitle", "kind", "source", "credit")
SPOKEN = ("dua", "ziyarat", "nahj", "khutba", "hadith")  # these must say which infallible they come from
# Letters, harakat and Quranic marks: everything whose change would alter the text itself.
CHARS = "\u0621-\u065f\u066e-\u06d3\u06d5-\u06dc\u06df-\u06e8\u06ea-\u06ed\u08d3-\u08ff"
AYAH = re.compile(r"\s*\(([0-9۰-۹٠-٩]+)\)")
MUSHAF = json.loads((TOOLS / "mushaf.json").read_text(encoding="utf-8"))
PREFIX = "(?:وَ|فَ)?(?:بِ|لِ|كَ)?"
FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
VOWELS = re.compile("[\u064b-\u065f\u0670]")


def read(path):
    """NFC puts shadda and vowel in one canonical order; sources store the pair either way round."""
    return unicodedata.normalize("NFC", path.read_text(encoding="utf-8"))


def words(text):
    text = re.sub(r"\([0-9۰-۹٠-٩]+\)", " ", text)
    return re.sub(f"[^{CHARS}]+", " ", text).split()


def glossary(group="all"):
    """words.md as {form: (meaning, root)}. A form written with vowels is matched with them, any other without.

    The entries of words/<group>.md, when a text names one, come first.
    """
    own = {} if group == "all" else entries(ROOT / "words" / f"{group}.md")
    # A vowelled form of words.md must not get ahead of the group's own unvowelled one.
    return own | {form: entry for form, entry in entries(ROOT / "words.md").items()
                  if form not in own and VOWELS.sub("", form).lstrip("~") not in own}


def entries(path):
    forms, twice = {}, []
    for line in read(path).splitlines():
        if line.startswith("#") or " | " not in line:
            continue
        root, *cells = [c.strip() for c in line.split("|")]
        for cell in cells:
            form, _, meaning = (s.strip() for s in cell.partition("="))
            if form in forms or "~" + skeleton(form) in forms:
                twice.append(form)
            forms[form] = (meaning, "" if root == "-" else " ".join(root))
            if VOWELS.search(form) and (form[-1] == "\u0651" or not VOWELS.match(form[-1])):  # no vowel on the last letter: any case and spelling of it
                forms["~" + skeleton(form)] = forms.pop(form)
    if twice:
        sys.exit(f"{path.name} lists a form twice: " + ", ".join(twice))
    return forms


def skeleton(word):
    """A vowelled word without what differs between spellings and cases: its last vowel, sukun, the vowel before a long letter."""
    word = re.sub("[\u064b-\u064d\u0670\u0652]", "", word)
    word = re.sub("\u064e(?=[اى])|\u064f(?=و(?![\u064e-\u0651]))|\u0650(?=ي(?![\u064e-\u0651]))", "", word)
    return re.sub("[\u064e-\u0650]+$", "", word)


def lookup(word, forms):
    """(headword, meaning, root) of a word, taking off an attached waw, fa, ba, lam or kaf when needed."""
    for start in dict.fromkeys(m.end() for p in ("", "[وف]َ", "[بلك][َِ]", "[وف]َ[بلك][َِ]") if (m := re.match(p, word))):
        for form in (word[start:], "~" + skeleton(word[start:]), VOWELS.sub("", word[start:])):
            if form in forms:
                return word[start:], *forms[form]
    return None


def add_common(parts, forms):
    """Give the words that have no meaning of their own in the box the one in words.md, at level 3."""
    out = []
    for part in parts:
        if isinstance(part, list):
            hit = lookup(part[1], forms) or lookup(part[0], forms)
            out.append(part + ([hit[2]] if hit and hit[2] else []))
        elif isinstance(part, dict):
            out.append(part)
        else:
            for piece in re.split(f"([{CHARS}]+)", part):
                hit = lookup(piece, forms) if piece else None
                if hit and hit[1]:
                    out.append([piece, hit[0], hit[1], 3] + ([hit[2]] if hit[2] else []))
                elif piece and out and isinstance(out[-1], str):
                    out[-1] += piece
                elif piece:
                    out.append(piece)
    return out


def parse(path):
    raw = read(path)
    _, head, body = raw.split("---\n", 2)
    meta = dict((s.strip() for s in line.split(":", 1)) for line in head.splitlines() if line.strip())
    boxes, errors, pending, part = [], [], None, False
    for no, line in enumerate(body.splitlines(), head.count("\n") + 3):
        line = line.strip()
        if not line:
            continue
        if part and (line.startswith("## ") or line.startswith("*")):
            errors.append(f"line {no}: the '~' above has no Arabic line after it")
            part = False
        if line.startswith("## "):
            boxes.append({"title": line[3:].strip(), "lines": [], "words": []})
        elif not boxes:
            errors.append(f"line {no}: text before the first '## ' box title")
        elif line == "~":
            if part or not boxes[-1]["lines"]:
                errors.append(f"line {no}: '~' separates two parts of a box, so it needs a line before and after it")
            part = True
        elif line.startswith("= "):
            if pending is None:
                errors.append(f"line {no}: translation without an Arabic line above it")
            else:
                pending["fa"] = line[2:].strip()
                pending = None
        elif m := re.match(r"\*(1?) (.+?):(.*)", line):
            boxes[-1]["words"].append((m[2].strip(), m[3].strip(), no, int(m[1] or 2)))
        else:
            if pending is not None:
                errors.append(f"line {no}: the Arabic line above has no translation")
            pending = {"ar": line.removeprefix("! "), "open": line.startswith("! "), "part": part}
            part = False
            boxes[-1]["lines"].append(pending)
    if part:
        errors.append("a '~' has no Arabic line after it")
    if pending is not None:
        errors.append("the last Arabic line has no translation")
    return meta, boxes, errors


def segments(ar, glosses, used, forms):
    """Split an Arabic line into plain strings, [text, headword, gloss] and ayah numbers.

    With forms (the words of words.md) each gloss also has its level, and its root when known.
    """
    marks = []
    for word, gloss, no, level in glosses:
        for m in re.finditer(f"(?<![{CHARS}]){PREFIX}{re.escape(word)}(?![{CHARS}])", ar):
            used.add(no)
            if not any(m.start() < e and s < m.end() for s, e, _ in marks):
                marks.append((m.start(), m.end(), [m.group(), word, gloss] + ([level] if forms else [])))
    marks += [(m.start(), m.end(), {"ayah": m.group(1)}) for m in AYAH.finditer(ar)]
    out, pos = [], 0
    for start, end, item in sorted(marks, key=lambda x: x[0]):
        if start > pos:
            out.append(ar[pos:start])
        out.append(item)
        pos = end
    if pos < len(ar):
        out.append(ar[pos:])
    if forms:
        out = add_common(out, forms)
    # A lone waw belongs to the next word: never leave it at the end of a visual line.
    return [re.sub(r"(^|\s)وَ ", "\\1وَ\u00a0", s) if isinstance(s, str) else s for s in out]


def sajda(tid, boxes):
    """Overline the words a prostration is for, and say at the end of its verse whether it is obligatory.

    Works on the finished boxes, through the `line` function that splits a line again around those words.
    """
    entry = MUSHAF["sajda"].get(tid.split("-")[1])
    lines = [l for box in boxes for l in box["lines"]]
    if not entry:
        return ["it has the sign of prostration; add the surah to 'sajda' in tools/mushaf.json"] if any("۩" in l["text"] for l in lines) else []
    phrase, must = unicodedata.normalize("NFC", entry["words"]), {"must": 1} if entry["must"] else {}
    at = [l for l in lines if phrase in l["text"]]
    end = [l for l in lines if {"ayah": str(entry["ayah"]).translate(FA)} in l["ar"]]
    if not at and not end:
        return []  # one verse alone, and not this one
    if len(at) != 1 or len(end) != 1 or at[0]["text"].count(phrase) != 1:
        return ["the words or the verse of the prostration in tools/mushaf.json do not match the text"]
    before, _, after = at[0]["text"].partition(phrase)
    split = at[0]["split"]
    at[0]["ar"] = split(before) + [{"sajda": split(phrase), **must}] + split(after)
    end[0]["ar"] += [" ", {"tag": "سجدهٔ واجب" if entry["must"] else "سجدهٔ مستحب", **must}]
    return []


def load(path):
    meta, boxes, errors = parse(path)
    errors += [f"front matter: '{k}' is missing" for k in REQUIRED if not meta.get(k)]
    if meta.get("kind") not in KINDS:
        errors.append(f"front matter: kind must be one of {', '.join(KINDS)}")
    who, bar, how = meta.get("from", "").partition(" | ")
    if meta.get("kind") in SPOKEN and not (who and how):
        errors.append("front matter: 'from: who | how we know' is missing")
    if errors:
        return None, errors
    source = "\n".join(l for l in read(ROOT / meta["source"]).splitlines()
                       if not l.startswith("#"))
    a, b = words(source), words(" ".join(l["ar"] for box in boxes for l in box["lines"]))
    if a != b:
        i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        errors.append(f"differs from the source at word {i + 1}: source '{' '.join(a[i:i + 4])}' "
                      f"/ text '{' '.join(b[i:i + 4])}' ({len(a)} vs {len(b)} words)")
    out, forms = [], glossary(meta["words"]) if meta.get("words") else None
    for box in boxes:
        used = set()
        split = lambda ar, box=box, used=used: segments(ar, box["words"], used, forms)
        lines = [{"ar": split(l["ar"]), "text": l["ar"], "split": split, "fa": l["fa"], "open": l["open"], **({"part": 1} if l["part"] else {})}
                 for l in box["lines"]]
        if not lines:
            errors.append(f"box '{box['title']}' is empty")
        errors += [f"line {no}: '{w}' is not in box '{box['title']}'"
                   for w, g, no, _ in box["words"] if no not in used]
        if meta["kind"] == "quran" and any(re.search("[،؛:.]", l["ar"]) for l in box["lines"]):
            errors.append(f"box '{box['title']}': no added punctuation inside Quranic text")
        out.append({"title": box["title"], "lines": lines})
    if meta["kind"] == "quran" and not errors:
        paginate(path.stem, out)
        errors += sajda(path.stem, out)
    for line in (l for box in out for l in box["lines"]):
        del line["text"], line["split"]
    return {"id": path.stem, **{k: meta.get(k, "") for k in ("title", "subtitle", "arabic_title", "kind", "credit")},
            "from": who, "how": how, **({"levels": 1} if forms else {}),
            **({"parts": 1} if any("part" in l for box in out for l in box["lines"]) else {}),
            "boxes": out, "count": len(a)}, errors


def paginate(tid, boxes):
    """Give each line of a surah its [page, juz] in the mushaf: those of the first verse number at or after it."""
    sura, at = int(tid.split("-")[1]), None
    for line in reversed([l for box in boxes for l in box["lines"]]):
        ayah = next((int(p["ayah"]) for p in line["ar"] if isinstance(p, dict) and "ayah" in p), None)
        if ayah:
            at = [bisect.bisect(MUSHAF[k], [sura, ayah]) for k in ("pages", "juz")]
        line["at"] = at


def b64(path):
    return base64.b64encode(path.read_bytes()).decode()


def main():
    texts, failed = [], False
    for path in sorted((ROOT / "texts").glob("*.md"), key=lambda p: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", p.stem)]):
        if sys.argv[2:] and path.stem not in sys.argv[2:]:  # check <id> ... looks at these alone
            continue
        text, errors = load(path)
        for e in errors:
            print(f"FAIL {path.name}: {e}")
        if errors:
            failed = True
            continue
        print(f"ok   {path.name}: {text['count']} words identical to source, {len(text['boxes'])} boxes")
        texts.append(text)
    if failed or not texts:
        sys.exit("Nothing was built." if failed else "No texts found.")
    if sys.argv[1:2] == ["check"]:
        return
    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    data = json.dumps({"kinds": KINDS, "texts": texts}, ensure_ascii=False, separators=(",", ":"))
    html = (TOOLS / "template.html").read_text(encoding="utf-8")
    for key, value in {"__AR_FONT__": b64(TOOLS / "fonts/FarazMatn.woff2"),
                       "__FA_FONT__": b64(TOOLS / "fonts/Vazirmatn.woff2"),
                       "__DATA__": data.replace("</", "<\\/")}.items():
        assert html.count(key) == 1, key
        html = html.replace(key, value)
    sw = (TOOLS / "sw.js").read_text(encoding="utf-8")
    version = hashlib.sha256((html + sw).encode()).hexdigest()[:12]
    assert html.count("__VERSION__") == 1
    (docs / "index.html").write_text(html.replace("__VERSION__", version), encoding="utf-8", newline="\n")
    (docs / "sw.js").write_text(sw.replace("__VERSION__", version), encoding="utf-8", newline="\n")
    (docs / "manifest.webmanifest").write_bytes((TOOLS / "manifest.webmanifest").read_bytes())
    (docs / ".nojekyll").touch()
    print(f"built docs/index.html, {len(html.encode()) // 1024} KB, version {version}")


if __name__ == "__main__":
    main()
