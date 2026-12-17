#!/usr/bin/env python3
"""Render a CUSTOM poster (cover / thumbnail card) for a Yarden video, 1080x1920 JPEG.
Usage:  python3 render_poster.py films/YYYY-MM-DD/spec.json films/YYYY-MM-DD/
Writes  films/YYYY-MM-DD/<slug>-poster.jpg  and prints its path.

The poster is NOT a frame of the film: it is a designed card, built fresh for every video
(Isaac, 2026-12-16). Buffer and the platforms refuse a separate cover-image upload for
videos, so add_poster.py splices this card in as the first 0.5 s of the film and the
publisher points Buffer's thumbnailOffset at it (see RUNBOOK "Video posters").

spec.json may carry a "poster" object (the video task writes it):
  "poster": {
    "headline": "More fertilizer ≠ <hl>more veggies</hl>",   # 3–7 words, ONE <hl> phrase (amber)
    "kicker":   "Garden myth",                                # ≤3 words: pillar / season / stakes
    "photo":    "harvest-02-basket-tomatoes-greens.jpg",      # our own photo (assets/photos); optional
    "focus":    "50% 40%"                                     # optional object-position for the photo
  }
Without "poster" the headline falls back to the hook (first 7 words) and a gradient ground.

POSTER RULES (high-engagement thumbnail practice, applied by the template):
  - One idea, 3–7 words, at ~130 px type so it reads at feed-thumbnail size (150 px wide).
  - High contrast: white display type on a dark-green shade over the photo; ONE amber highlight.
  - The headline sits in the centre 4:5 band (y 560–1360) so Instagram/Facebook grid crops,
    the TikTok profile grid and the 9:16 player all show it; nothing in the platform UI zones.
  - One concrete subject photo from our own library (never stock, never generated, no faces).
  - Kicker pill names the stakes ("Garden myth", "Plant now", "December"); no CTA, no URL,
    no emoji, no caption text repeated. Small Yarden wordmark bottom-left for recognition.
Prints "WARNING ..." on stderr if the headline is over 7 words or overflows its box.
"""
import json, os, sys, re, html, base64, pathlib
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
def _first(*cands):
    for c in cands:
        if c and c.exists():
            return c
    return cands[-1]
LOGO = _first(HERE / "assets" / "yarden-logo.png", HERE / "yarden-logo.png")
PHOTOS = _first(HERE / "assets" / "photos", HERE / "photos")

def hl(s):
    s = html.escape(s, quote=False)
    return s.replace("&lt;hl&gt;", '<span class="hl">').replace("&lt;/hl&gt;", "</span>")

def data_uri(p):
    mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
    return f"data:{mime};base64,{base64.b64encode(p.read_bytes()).decode()}"

PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Fredoka:wght@600;700&family=Nunito:wght@700&display=swap" rel="stylesheet">
<style>
:root{--green-900:#073618;--green-600:#0f7a36;--amber-300:#fcd34d;--amber-200:#fde68a;--green-50:#ecfdf3}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1080px;height:1920px;overflow:hidden;background:var(--green-900)}
.poster{position:relative;width:1080px;height:1920px;overflow:hidden;font-family:"Nunito",sans-serif;color:#fff}
.bg{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.hero{position:absolute;inset:0;background:linear-gradient(160deg,#0c5f2b 0%,#16a34a 55%,#34d474 100%)}
.shade{position:absolute;inset:0;background:
  linear-gradient(180deg,rgba(7,54,24,.35) 0%,rgba(7,54,24,.55) 30%,rgba(7,54,24,.78) 50%,rgba(7,54,24,.55) 72%,rgba(7,54,24,.35) 100%)}
.hero ~ .shade{background:radial-gradient(circle at 50% 50%,rgba(7,54,24,.35) 0%,rgba(7,54,24,.1) 60%,rgba(7,54,24,0) 100%)}
/* The centre 4:5 band: survives the IG/FB grid crop and the TikTok profile tile. */
.band{position:absolute;left:72px;right:72px;top:560px;height:800px;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;gap:44px}
.kicker{display:inline-flex;align-items:center;font-family:"Fredoka",sans-serif;font-weight:700;font-size:40px;letter-spacing:.08em;text-transform:uppercase;
  background:var(--amber-300);color:var(--green-900);padding:18px 44px;border-radius:9999px}
.headline{font-family:"Fredoka",sans-serif;font-weight:700;font-size:136px;line-height:1.04;letter-spacing:-.02em;
  text-shadow:0 6px 30px rgba(0,0,0,.45),0 2px 4px rgba(0,0,0,.35);text-wrap:balance}
.headline.md{font-size:118px}.headline.sm{font-size:100px}
.headline .hl{color:var(--amber-200)}
.logo{position:absolute;left:72px;bottom:400px;height:72px;filter:drop-shadow(0 4px 12px rgba(0,0,0,.5))}
.logo.light{filter:brightness(0) invert(1) drop-shadow(0 4px 12px rgba(0,0,0,.5))}
</style></head><body>
<div class="poster">__GROUND__<div class="shade"></div>
<div class="band">__KICKER__<div class="headline __SIZE__" id="h">__HEADLINE__</div></div>
<img class="logo light" src="__LOGO__" alt="Yarden">
</div></body></html>"""

OVERFLOW_JS = """() => { const h=document.getElementById('h'), b=h.parentElement;
  return (b.scrollHeight > b.clientHeight + 2) || (h.scrollWidth > h.clientWidth + 2) }"""

def poster_fields(spec):
    p = spec.get("poster") or {}
    headline = p.get("headline")
    if not headline:
        ws = re.sub(r"[.!?]+$", "", spec.get("hook", spec.get("topic", "")).strip()).split()
        headline = " ".join(ws[:7]) + ("…" if len(ws) > 7 else "")
        print("WARNING poster: no spec.poster.headline, using the hook", file=sys.stderr)
    n = len(re.sub(r"<[^>]+>", "", headline).split())
    if n > 7:
        print(f"WARNING poster headline has {n} words (max 7): {headline}", file=sys.stderr)
    if "<hl>" not in headline:
        print("WARNING poster headline has no <hl> highlight phrase", file=sys.stderr)
    return headline, p.get("kicker"), p.get("photo"), p.get("focus")

def build_html(spec):
    headline, kicker, photo, focus = poster_fields(spec)
    pp = PHOTOS / photo if photo else None
    if pp and pp.exists():
        style = f' style="object-position:{html.escape(focus)}"' if focus else ""
        ground = f'<img class="bg" src="{data_uri(pp)}" alt=""{style}>'
    else:
        if photo:
            print(f"WARNING poster photo not found: {photo} (gradient ground used)", file=sys.stderr)
        ground = '<div class="hero"></div>'
    plain = re.sub(r"<[^>]+>", "", headline)
    size = "" if len(plain) <= 28 else ("md" if len(plain) <= 40 else "sm")
    k = f'<div class="kicker">{hl(kicker)}</div>' if kicker else ""
    return (PAGE.replace("__GROUND__", ground).replace("__KICKER__", k).replace("__SIZE__", size)
                .replace("__HEADLINE__", hl(headline)).replace("__LOGO__", data_uri(LOGO)))

def render(spec_path, out_dir):
    spec = json.loads(pathlib.Path(spec_path).read_text())
    out = pathlib.Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    dest = out / f"{spec['slug']}-poster.jpg"
    chrome = os.environ.get("CHROME_PATH") or next((c for c in ("/opt/pw-browsers/chromium", "/usr/bin/google-chrome") if os.path.exists(c)), None)
    with sync_playwright() as p:
        browser = p.chromium.launch(**({"executable_path": chrome} if chrome else {}), args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
        page.set_content(build_html(spec), wait_until="networkidle")
        page.evaluate("document.fonts.ready"); page.wait_for_timeout(300)
        if page.evaluate(OVERFLOW_JS):
            print("WARNING poster headline overflows its box — shorten it", file=sys.stderr)
        page.screenshot(path=str(dest), type="jpeg", quality=92)
        browser.close()
    return str(dest)

if __name__ == "__main__":
    print(render(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else pathlib.Path(sys.argv[1]).parent))
