"""Verify every text in texts/ against its source and build the single-page app in docs/.

    python -X utf8 tools/faraz.py          verify + build
    python -X utf8 tools/faraz.py check    verify only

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


def read(path):
    """NFC puts shadda and vowel in one canonical order; sources store the pair either way round."""
    return unicodedata.normalize("NFC", path.read_text(encoding="utf-8"))


def words(text):
    text = re.sub(r"\([0-9۰-۹٠-٩]+\)", " ", text)
    return re.sub(f"[^{CHARS}]+", " ", text).split()


def parse(path):
    raw = read(path)
    _, head, body = raw.split("---\n", 2)
    meta = dict((s.strip() for s in line.split(":", 1)) for line in head.splitlines() if line.strip())
    boxes, errors, pending = [], [], None
    for no, line in enumerate(body.splitlines(), head.count("\n") + 3):
        line = line.strip()
        if not line:
            continue
        if line.startswith("## "):
            boxes.append({"title": line[3:].strip(), "lines": [], "words": []})
        elif not boxes:
            errors.append(f"line {no}: text before the first '## ' box title")
        elif line.startswith("= "):
            if pending is None:
                errors.append(f"line {no}: translation without an Arabic line above it")
            else:
                pending["fa"] = line[2:].strip()
                pending = None
        elif line.startswith("* "):
            word, _, gloss = line[2:].partition(":")
            boxes[-1]["words"].append((word.strip(), gloss.strip(), no))
        else:
            if pending is not None:
                errors.append(f"line {no}: the Arabic line above has no translation")
            pending = {"ar": line.removeprefix("! "), "open": line.startswith("! ")}
            boxes[-1]["lines"].append(pending)
    if pending is not None:
        errors.append("the last Arabic line has no translation")
    return meta, boxes, errors


def segments(ar, glosses, used):
    """Split an Arabic line into plain strings, [text, headword, gloss] and ayah numbers."""
    marks = []
    for word, gloss, no in glosses:
        for m in re.finditer(f"(?<![{CHARS}]){PREFIX}{re.escape(word)}(?![{CHARS}])", ar):
            used.add(no)
            if not any(m.start() < e and s < m.end() for s, e, _ in marks):
                marks.append((m.start(), m.end(), [m.group(), word, gloss]))
    marks += [(m.start(), m.end(), {"ayah": m.group(1)}) for m in AYAH.finditer(ar)]
    out, pos = [], 0
    for start, end, item in sorted(marks, key=lambda x: x[0]):
        if start > pos:
            out.append(ar[pos:start])
        out.append(item)
        pos = end
    if pos < len(ar):
        out.append(ar[pos:])
    # A lone waw belongs to the next word: never leave it at the end of a visual line.
    return [re.sub(r"(^|\s)وَ ", "\\1وَ\u00a0", s) if isinstance(s, str) else s for s in out]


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
    out = []
    for box in boxes:
        used = set()
        lines = [{"ar": segments(l["ar"], box["words"], used), "fa": l["fa"], "open": l["open"]}
                 for l in box["lines"]]
        if not lines:
            errors.append(f"box '{box['title']}' is empty")
        errors += [f"line {no}: '{w}' is not in box '{box['title']}'"
                   for w, g, no in box["words"] if no not in used]
        if meta["kind"] == "quran" and any(re.search("[،؛:.]", l["ar"]) for l in box["lines"]):
            errors.append(f"box '{box['title']}': no added punctuation inside Quranic text")
        out.append({"title": box["title"], "lines": lines})
    if meta["kind"] == "quran" and not errors:
        paginate(path.stem, out)
    return {"id": path.stem, **{k: meta.get(k, "") for k in ("title", "subtitle", "arabic_title", "kind", "credit")},
            "from": who, "how": how,
            "boxes": out, "count": len(a)}, errors


def paginate(tid, boxes):
    """Give each line of a surah its [page, juz] in the mushaf: those of the first verse number at or after it."""
    sura, at = int(tid.split("-")[1]), None
    for line in reversed([l for box in boxes for l in box["lines"]]):
        ayah = next((int(p["ayah"]) for p in line["ar"] if isinstance(p, dict)), None)
        if ayah:
            at = [bisect.bisect(MUSHAF[k], [sura, ayah]) for k in ("pages", "juz")]
        line["at"] = at


def b64(path):
    return base64.b64encode(path.read_bytes()).decode()


def main():
    texts, failed = [], False
    for path in sorted((ROOT / "texts").glob("*.md"), key=lambda p: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", p.stem)]):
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
    if sys.argv[1:] == ["check"]:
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
    (docs / "index.html").write_text(html, encoding="utf-8", newline="\n")
    sw = (TOOLS / "sw.js").read_text(encoding="utf-8")
    version = hashlib.sha256((html + sw).encode()).hexdigest()[:12]
    (docs / "sw.js").write_text(sw.replace("__VERSION__", version), encoding="utf-8", newline="\n")
    (docs / "manifest.webmanifest").write_bytes((TOOLS / "manifest.webmanifest").read_bytes())
    (docs / ".nojekyll").touch()
    print(f"built docs/index.html, {len(html.encode()) // 1024} KB, version {version}")


if __name__ == "__main__":
    main()
