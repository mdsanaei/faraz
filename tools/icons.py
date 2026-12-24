"""Draw the app icons into docs/ (needs playwright; run only when the icon design changes)."""
import base64
from pathlib import Path
from playwright.sync_api import sync_playwright

TOOLS = Path(__file__).resolve().parent
DOCS = TOOLS.parent / "docs"
FONT = base64.b64encode((TOOLS / "fonts/FarazMatn.woff2").read_bytes()).decode()
# A dotless feh in the text face, with its dot added as the red rhombus of the old scribes.
PAGE = """<style>@font-face{font-family:M;src:url(data:font/woff2;base64,%s)}body{margin:0}</style>
<svg width="512" height="512" viewBox="0 0 512 512"><rect width="512" height="512" fill="#23479b"/>
<g transform="translate(256 256) scale(%s) translate(-256 -256)">
<text id="t" font-family="M" font-size="400" fill="#fff" stroke="#fff" stroke-width="9">\u06a1</text>
<rect id="d" width="52" height="52" fill="#ff8a6b"/></g></svg>
<script>document.fonts.load('400px M','\u06a1').then(()=>{const b=t.getBBox();
const c=document.createElement('canvas').getContext('2d');c.font='400px M';const m=c.measureText('\u06a1');
const w=m.actualBoundingBoxRight+m.actualBoundingBoxLeft,h=m.actualBoundingBoxAscent+m.actualBoundingBoxDescent;
const s=Math.min(340/w,230/h);t.setAttribute('font-size',400*s);
const x=256-w*s/2+m.actualBoundingBoxLeft*s,y=296+(m.actualBoundingBoxAscent-m.actualBoundingBoxDescent)*s/2;
t.setAttribute('x',x);t.setAttribute('y',y);
d.setAttribute('transform',`translate(${256+w*s/2-62} ${296-h*s/2-62}) rotate(45) translate(-26 -26)`);
document.title='ready'})</script>"""

with sync_playwright() as p:
    browser = p.chromium.launch()
    for name, px, scale in (("icon-512", 512, 1), ("icon-192", 192, 1), ("apple-touch-icon", 180, 1), ("icon-maskable", 512, .8)):
        page = browser.new_page(viewport={"width": 512, "height": 512}, device_scale_factor=1)
        page.set_content(PAGE % (FONT, scale))
        page.wait_for_function("document.title==='ready'")
        if px != 512:
            page.evaluate("px=>{const s=document.querySelector('svg');s.setAttribute('width',px);s.setAttribute('height',px)}", px)
            page.set_viewport_size({"width": px, "height": px})
        page.screenshot(path=str(DOCS / f"{name}.png"))
        page.close()
    browser.close()
print("icons written")
