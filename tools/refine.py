"""Divide a text into boxes and smaller units, and give its words three levels, without retyping any Arabic.

    python -X utf8 tools/refine.py show <id>              numbered boxes and rows, without vowels, with the meanings each box has
    python -X utf8 tools/refine.py words <group> <id>...  words with no common meaning yet, and the common meanings already in force
    python -X utf8 tools/refine.py apply <id> <file>      carry out the directives in <file>

Directives, one per line; box and row numbers are always those of the last `show` (nothing shifts while the file is applied):
    3 title نابودی شهرهای نافرمان       new title of box 3
    3 cut 5 هدایت استوار قرآن           a new box with this title begins at row 5 of box 3 (its meanings are shared out by themselves)
    4 join                              box 4 becomes part of box 3
    3 part 4 9                          a smaller unit begins at rows 4 and 9 of box 3 (replaces the ones it had)
    3 shift 5 4                         the first 4 words of row 6 belong at the end of row 5 (a line that was cut at the wrong word)
    3 rare فجاسوا نفيرا                 these words that already have a meaning in box 3 become level 1
    3 word بأس = نیرو، توان جنگی        a new meaning, level 2; `rareword` instead of `word` makes it level 1
    3 drop فضل                          remove a meaning from box 3
    group quran-long                    the text also uses words/quran-long.md
Words are written without vowels; the vowelled form is taken from the row.
"""
import json
import re
import sys
from collections import Counter, defaultdict

import faraz as F

ROOT = F.ROOT
bare = lambda s: F.VOWELS.sub("", s)


def rows(box):
    return " ".join(l["ar"] for l in box["lines"])


def show(tid):
    meta, boxes, errors = F.parse(ROOT / "texts" / f"{tid}.md")
    print(f"# {tid} {meta['title']}  words: {meta.get('words', '-')}", *errors)
    sections = json.loads(F.read(ROOT / "tools" / "mizan.json")).get(tid.removeprefix("quran-")) if meta["kind"] == "quran" else None
    if sections:
        print("# sections of al-Mizan (verses):", " ".join(f"{a}-{b}" for a, b in sections))
    for i, box in enumerate(boxes, 1):
        print(f"\n[{i}] {box['title']}")
        for j, l in enumerate(box["lines"], 1):
            print(f"{'~ ' if l['part'] else ''}{j}{'!' if l['open'] else ''} {bare(l['ar'])} = {l['fa']}")
        if box["words"]:
            print("  * " + " | ".join(f"{'1 ' if lv == 1 else ''}{bare(w)}: {g}" for w, g, _, lv in box["words"]))


def words(group, ids):
    own = ROOT / "words" / f"{group}.md"
    forms = F.glossary(group if own.exists() else "all")
    miss, used = defaultdict(Counter), defaultdict(set)
    seen = {bare(w) for tid in ids for box in F.parse(ROOT / "texts" / f"{tid}.md")[1] for w in F.words(rows(box))}
    for tid in ids:
        for box in F.parse(ROOT / "texts" / f"{tid}.md")[1]:
            for w in F.words(rows(box)):
                if not re.search("[\u0621-\u064a]", w):
                    continue
                hit = F.lookup(w, forms)
                if hit and hit[1]:
                    used[hit[1]].add(hit[0])
                elif not hit:
                    cut = re.match("[وف]َ", w) and bare(w)[1:] in seen  # an attached waw or fa, not a letter of the root
                    miss[bare(w)[1:] if cut else bare(w)][w[2:] if cut else w] += 1
    print(f"# {len(miss)} forms without a common meaning (the vowelled ones are shown only when a form is read in more than one way)")
    print(" ".join(f"{k}{n if (n := sum(c.values())) > 1 else ''}" + (f"({'/'.join(c)})" if len({F.skeleton(w) for w in c}) > 1 else "")
                   for k, c in sorted(miss.items(), key=lambda x: -sum(x[1].values()))))
    by_form = defaultdict(lambda: defaultdict(set))
    for meaning, spelled in used.items():
        for w in spelled:
            by_form[bare(w)][meaning].add(w)
    twofold = {f for f, m in by_form.items() if any(len({F.skeleton(w) for w in v}) > 1 for v in m.values())}
    print("\n# one meaning in force for different readings: check each, and part them by writing the forms with vowels in the group's own file")
    print(" ; ".join(f"{'/'.join(sorted(v))}={m}" for f in by_form if f in twofold for m, v in by_form[f].items()))
    print("\n# other common meanings in force; a sense that is wrong for these texts is corrected in the group's own file, for one place with `word`")
    print(" ; ".join(f"{f}={m}" for f in by_form if f not in twofold for m in by_form[f]))


def spell(word, text):
    """The vowelled form of a word, or of words in a row, as it stands in the text, without the attached waw or preposition."""
    tokens, n = re.findall(f"[{F.CHARS}]+", text), len(word.split())
    for pre in ("", "و", "ف", "ب", "ل", "ك", "وب", "ول", "وك", "فب", "فل"):
        for i in range(len(tokens) - n + 1):
            found = " ".join(tokens[i:i + n])
            if bare(found) == pre + word:
                return re.sub("^" + "".join(f"{c}[\u064b-\u065f]*" for c in pre), "", found)
    return None


def apply(tid, path):
    file = ROOT / "texts" / f"{tid}.md"
    raw = F.read(file)
    _, head, _ = raw.split("---\n", 2)
    meta, boxes, errors = F.parse(file)
    cuts, joins = defaultdict(dict), set()
    boxes = [{**b, "words": [[w, g, lv] for w, g, _, lv in b["words"]]} for b in boxes]
    for no, line in enumerate(open(path, encoding="utf-8").read().splitlines(), 1):
        line = F.unicodedata.normalize("NFC", line.strip())
        if not line or line.startswith("#"):
            continue
        if line.startswith("group "):
            head = re.sub(r"(?m)^words:.*\n", "", head) + f"words: {line.split()[1]}\n"
            continue
        m = re.match(r"(\d+) (title|cut|join|part|shift|rareword|rare|word|drop)\b ?(.*)", line)
        if not m or not 1 <= int(m[1]) <= len(boxes):
            errors.append(f"directive {no}: not understood: {line}")
            continue
        n, what, rest = int(m[1]) - 1, m[2], m[3].strip()
        box = boxes[n]
        if what == "title":
            box["title"] = rest
        elif what == "join":
            joins.add(n)
        elif what == "cut":
            row, _, title = rest.partition(" ")
            if not row.isdigit() or not 1 < int(row) <= len(box["lines"]) or not title:
                errors.append(f"directive {no}: cut needs a row after the first and a title")
            else:
                cuts[n][int(row) - 1] = title
        elif what == "part":
            at = {int(x) - 1 for x in rest.split()}
            if at and not (min(at) > 0 and max(at) < len(box["lines"])):
                errors.append(f"directive {no}: part rows must be 2 to {len(box['lines'])}")
            for j, l in enumerate(box["lines"]):
                l["part"] = j in at
        elif what == "shift":
            row, count = (int(x) for x in rest.split())
            tokens = box["lines"][row]["ar"].split()
            box["lines"][row - 1]["ar"] += " " + " ".join(tokens[:count])
            box["lines"][row]["ar"] = " ".join(tokens[count:])
        elif what in ("word", "rareword"):
            word, _, gloss = (s.strip() for s in rest.partition("="))
            found = spell(bare(word), rows(box))
            if not found or not gloss:
                errors.append(f"directive {no}: '{word}' is not in box {n + 1}, or has no meaning")
            else:
                box["words"] = [w for w in box["words"] if w[0] != found] + [[found, gloss, 1 if what == "rareword" else 2]]
        else:
            for word in rest.split() if what == "rare" else [rest]:
                hits = [w for w in box["words"] if word in (bare(w[0]), re.sub("^[وفبلك]", "", bare(w[0])))]
                if not hits:
                    errors.append(f"directive {no}: '{word}' has no meaning in box {n + 1}")
                for w in hits:
                    if what == "rare":
                        w[2] = 1
                    else:
                        box["words"].remove(w)
    if errors:
        sys.exit("Nothing was changed.\n" + "\n".join(errors))
    done = []
    for n, box in enumerate(boxes):
        if n in joins and done:
            done[-1]["lines"] += box["lines"]
            done[-1]["words"] += [w for w in box["words"] if w[0] not in {x[0] for x in done[-1]["words"]}]
            continue
        starts = [0, *sorted(cuts[n]), len(box["lines"])]
        for a, b in zip(starts, starts[1:]):
            lines = box["lines"][a:b]
            text = rows({"lines": lines})
            hit = [w for w in box["words"] if re.search(f"(?<![{F.CHARS}]){F.PREFIX}{re.escape(w[0])}(?![{F.CHARS}])", text)]
            done.append({"title": cuts[n].get(a, box["title"]), "lines": lines, "words": hit})
    out = ["---\n" + head + "---\n"]
    for box in done:
        out.append(f"\n## {box['title']}\n")
        for j, l in enumerate(box["lines"]):
            out.append(("\n~\n" if l["part"] and j else "") + f"\n{'! ' if l['open'] else ''}{l['ar']}\n= {l['fa']}\n")
        if box["words"]:
            out.append("\n" + "".join(f"*{'1' if lv == 1 else ''} {w}: {g}\n" for w, g, lv in box["words"]))
    file.write_text("".join(out), encoding="utf-8", newline="\n")
    text, errors = F.load(file)
    print(*(f"FAIL {e}" for e in errors) if errors else [f"ok {tid}: {len(done)} boxes, {sum(l['part'] for b in done for l in b['lines'])} unit marks, "
          f"{sum(len(b['words']) for b in done)} meanings"], sep="\n")
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "show":
        show(args[1])
    elif len(args) > 2 and args[0] == "words":
        words(args[1], args[2:])
    elif len(args) == 3 and args[0] == "apply":
        apply(args[1], args[2])
    else:
        sys.exit(__doc__)
