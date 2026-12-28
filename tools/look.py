"""Check a built text in a real browser and take one picture: python -X utf8 tools/look.py <id> <out.png>

Checks: the reading place comes back after leaving, rows level with each other, a tapped row goes to the top (and in the tap mode only its own translation is open), the text heads the recent list and is found by its Arabic and its translation, no sideways scroll at the largest size, every meaning opens on screen, no errors.
"""
import io
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

tid, out = sys.argv[1:]
URL = (Path(__file__).resolve().parent.parent / "docs/index.html").as_uri() + "#/" + tid
LEVEL = """[...document.querySelectorAll('.band')].filter(b => { const [a, f] = [...b.children].map(x => x.getBoundingClientRect());
  return Math.abs(a.top - f.top) > 1 || Math.abs(a.bottom - f.bottom) > 1 }).length"""
POPS = """() => { let n = 0; for (const w of document.querySelectorAll('.w')) { w.scrollIntoView({block: 'center', behavior: 'instant'}); w.click();
  const r = document.getElementById('pop').getBoundingClientRect(); if (!r.width || r.left < 0 || r.right > innerWidth || r.top < 0 || r.bottom > innerHeight) n++; w.click() } return n }"""
TAP = """() => { const bar = document.querySelector('.bar').getBoundingClientRect().bottom; let n = 0;
  for (const b of document.querySelectorAll('.band')) { b.querySelector('.ar').click();
    const open = [...document.querySelectorAll('.band .fa')].filter(f => f.offsetHeight), t = b.getBoundingClientRect().top - bar;
    if (open.length !== 1 || open[0].parentNode !== b || t < 0 || t > 8) n++ } return n }"""
# Every pause sign: on the row of the word before it, and clear of that word.
STOPS = """() => [...document.querySelectorAll('.ar .waqf')].filter(s => { const w = document.createTreeWalker(s.closest('.ar'), NodeFilter.SHOW_TEXT); w.currentNode = s.firstChild;
  let t = w.previousNode(); while (t && !t.data.trim()) t = w.previousNode(); const r = document.createRange(); r.setStart(t, t.data.trimEnd().length - 1); r.setEnd(t, t.data.trimEnd().length);
  const a = r.getBoundingClientRect(), b = s.getBoundingClientRect(), em = parseFloat(getComputedStyle(s).fontSize); return Math.abs(a.top - b.top) > 2 || a.left - b.right < .2 * em }).length"""
PLUS = ".tools .choice:last-child button:last-child"
RAISE = """() => { const bar = document.querySelector('.bar').getBoundingClientRect().bottom; let n = 0;
  for (const b of document.querySelectorAll('.band')) { b.querySelector('.ar').click();
    const t = b.getBoundingClientRect().top - bar; if (t < 0 || t > 8) n++ } return n }"""
with sync_playwright() as p:
    browser, errors, shots, bad = p.chromium.launch(), [], [], 0
    for width in (1100, 360):
        page = browser.new_page(viewport={"width": width, "height": 800}, reduced_motion="reduce")
        page.set_default_timeout(8000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(URL)
        page.wait_for_selector(".band")
        shots.append(Image.open(io.BytesIO(page.screenshot(full_page=True))))
        bad += (n := page.evaluate(STOPS))
        print(f"{width}px: {n} pause signs away from their word or on it")
        bad += (n := page.evaluate(RAISE))
        print(f"{width}px: {n} tapped rows not at the top")
        page.click(".more")
        page.click(".tools .choice:first-child button:nth-child(2)")
        page.click(".more")
        bad += (n := page.evaluate(TAP))
        print(f"{width}px: {n} tapped rows without their own translation alone, in the tap mode")
        page.click(".more")
        page.click(".tools .choice:first-child button:first-child")
        page.click(".more")
        page.evaluate("scrollTo(0, 0)")
        if width > 720:
            bad += (n := page.evaluate(LEVEL))
            print(f"{page.locator('.band').count()} rows, {n} not level; {page.locator('.w').count()} words with a meaning")
        else:
            page.evaluate("scrollTo({top: document.querySelectorAll('.band')[Math.min(14, document.querySelectorAll('.band').length >> 1)].getBoundingClientRect().top + scrollY - 60, behavior: 'instant'})")
            before = page.evaluate("where()")
            page.click(".back")
            page.locator(f".home a[href='#/{tid}']").first.click()
            page.wait_for_timeout(200)
            moved = [page.evaluate("where()")]
            page.wait_for_timeout(300)
            page.reload()
            page.wait_for_selector(".band")
            page.wait_for_timeout(200)
            moved.append(page.evaluate("where()"))
            page.click(".more")  # the tools are behind one button
            page.click(PLUS)
            moved.append(page.evaluate("where()"))
            lost = sum(m is None or abs(sum(m) - sum(before)) > .1 for m in moved)
            if lost:
                print("   before", before, "after", moved)
            if page.locator(".top").is_visible():  # a short text has nowhere to scroll back from
                page.click(".top")
            else:
                page.evaluate("scrollTo(0, 0)")
            page.wait_for_function("scrollY === 0")
            bad += lost
            print(f"reading place lost in {lost} of 3 cases (left and returned, reloaded, resized)")
            if not page.locator(".tools").is_visible():
                page.click(".more")
            while page.locator(PLUS).is_enabled():
                page.click(PLUS)
            bad += (n := page.evaluate(STOPS))
            print(f"phone, largest size: {n} pause signs away from their word or on it")
            page.click(".choice:nth-child(2) button:last-child")  # every meaning, not only those of the usual level
            page.click(".more")  # an open panel takes the first tap
            bad += (o := page.evaluate("Math.max(0, document.documentElement.scrollWidth - innerWidth)")) + (n := page.evaluate(POPS))
            print(f"phone: {o}px overflow, {n} meanings off screen")
        page.goto(URL.split("#")[0] + "#/")
        page.wait_for_selector(".home input")
        first = page.locator(".home li a").first.get_attribute("href")
        missed = first != "#/" + tid
        for key in (0, 1):  # the longest row of the text, looked up by its Arabic and then by its translation
            at, words = page.evaluate("([id, k]) => { const r = everyRow().filter(r => r.t.id === id).sort((a, b) => b.ar.length - a.ar.length)[0]; return [r.at, r.keys[k].split(' ').slice(0, 12).join(' ')] }", [tid, key])
            page.fill(".home input", words)
            page.locator(f".home a[href='{at}']").first.click()
            page.wait_for_selector(".found")
            top = page.evaluate("(() => { const b = document.querySelector('.found'); return b.getBoundingClientRect().top - document.querySelector('.bar').getBoundingClientRect().bottom })()")
            missed += not 0 <= top <= 8
            page.click(".back")
            page.wait_for_selector(".home mark")
            missed += page.input_value(".home input") != words
        bad += missed
        print(f"{width}px: {int(missed)} of 5 search and recent checks failed")
    browser.close()
desk, phone = shots
phone = phone.crop((0, 0, 360, min(phone.height, desk.height)))
sheet = Image.new("RGB", (desk.width + 370, desk.height), "gray")
sheet.paste(desk, (0, 0))
sheet.paste(phone, (desk.width + 10, 0))
sheet.save(out)
print("errors:", errors or "none")
sys.exit(1 if bad or errors else 0)
