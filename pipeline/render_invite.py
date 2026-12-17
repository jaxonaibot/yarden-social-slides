#!/usr/bin/env python3
"""Class INVITE video (Isaac, 2026-12-17): the Tuesday before each free class, a 15–20 s faceless film
made of three designed scenes + one voice line + background music, staged like the Mon/Wed/Fri films.
This script renders the SCENES (PNG frames) and writes the voice line; build_invite.py turns them into the MP4.

Usage:  python3 render_invite.py spec.json out_dir/
Writes  out_dir/scene-01.png, scene-02.png, scene-03.png (1080x1920), out_dir/voice.txt, out_dir/scenes.json

spec.json:
{
  "slug": "2027-01-12-class-invite", "format": "invite", "date": "2027-01-12",
  "classDate": "2027-01-16", "classTime": "10:00 AM", "instructor": "Jason",
  "venueName": "Bay Area Makerfarm", "venueAddress": "2631 Main St, Alameda, CA 94501",
  "photo": "bed-02-three-beds-red-shed-kale-chard.jpg",        # scene 1 background (our own photo, no people)
  "photo2": "harvest-03-carrots-beets-chard-tomatoes.jpg",      # scene 3 banner (optional)
  "takeaways": ["What to plant right now in our area", "How much sun, water and feeding your space needs", "A plan for your own yard, balcony or raised bed"],
  "captions": {...}
}
Rules: faceless (no people in the photos), FREE + in person + every two weeks + Jason + venue said accurately,
no curriculum beyond soil / water / sunlight / what-to-plant-when + leaving with a plan. Scene text is fixed by
this template so the date, time and address are always right; the task only chooses photos and captions.
"""
import json, sys, os, html, base64, pathlib, datetime
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
def _first(*c):
    for p in c:
        if p.exists(): return p
    return c[-1]
LOGO = _first(HERE / "assets" / "yarden-logo.png", HERE / "yarden-logo.png")
PHOTOS = _first(HERE / "assets" / "photos", HERE / "photos")
SCENE_SECONDS = [9.0, 8.0, 8.0]   # 23.8 s film: the voice line runs ~21 s at speed 1.08 (Mac test, 2026-12-17)

def data_uri(p):
    mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
    return f"data:{mime};base64,{base64.b64encode(p.read_bytes()).decode()}"

def photo(name):
    p = PHOTOS / name if name else None
    return data_uri(p) if p and p.exists() else None

def nice_date(iso):
    d = datetime.date.fromisoformat(iso)
    return d.strftime("%A, %B ") + str(d.day), d.strftime("%a %b ") + str(d.day), d

CSS = """
<link href="https://fonts.googleapis.com/css2?family=Fredoka:wght@600;700&family=Nunito:wght@400;700&family=Caveat:wght@400&display=swap" rel="stylesheet">
<style>
:root{--g50:#ecfdf3;--g100:#d1fae0;--g600:#0f7a36;--g700:#0c5f2b;--g800:#0a4a22;--g900:#073618;--a200:#fde68a;--a300:#fcd34d;--a400:#fbbf24;--paper:#fefcf7;--sand:#fff8ee}
*{box-sizing:border-box;margin:0;padding:0}html,body{width:1080px;height:1920px;overflow:hidden}
body{font-family:"Nunito",sans-serif;color:var(--g900);-webkit-font-smoothing:antialiased}
.scene{position:relative;width:1080px;height:1920px;overflow:hidden}
.bg{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.shade{position:absolute;inset:0;background:linear-gradient(180deg,rgba(7,54,24,.45) 0%,rgba(7,54,24,.7) 50%,rgba(7,54,24,.92) 100%)}
.safe{position:absolute;left:84px;right:84px;top:300px;bottom:300px;display:flex;flex-direction:column;justify-content:center;gap:36px}
.center{align-items:center;text-align:center}
.pill{display:inline-flex;align-self:center;font-family:"Fredoka",sans-serif;font-weight:700;font-size:44px;letter-spacing:.1em;text-transform:uppercase;background:var(--a300);color:var(--g900);padding:20px 48px;border-radius:9999px}
.script{font-family:"Caveat",cursive;font-size:76px;line-height:1;color:var(--a200)}
.title{font-family:"Fredoka",sans-serif;font-weight:700;font-size:118px;line-height:1.04;letter-spacing:-.02em;color:#fff;text-shadow:0 6px 30px rgba(0,0,0,.4)}
.title .hl{color:var(--a200)}
.when{font-family:"Fredoka",sans-serif;font-weight:700;font-size:72px;color:#fff;line-height:1.15}
.where{font-size:44px;line-height:1.4;color:var(--g50);font-weight:700}
.where small{display:block;font-weight:400;font-size:40px;opacity:.9}
.url{font-family:"Fredoka",sans-serif;font-weight:600;font-size:50px;color:var(--a200)}
/* scene 2 */
.forest{background:linear-gradient(170deg,#0a4a22 0%,#0c5f2b 100%)}
.forest .safe{justify-content:center;gap:44px}
.h2{font-family:"Fredoka",sans-serif;font-weight:700;font-size:92px;line-height:1.1;color:#fff}
.h2 .hl{color:var(--a200)}
.check{display:flex;gap:30px;align-items:flex-start;font-size:52px;line-height:1.35;color:#fff;font-weight:700}
.check::before{content:"✓";font-family:"Fredoka",sans-serif;font-weight:700;color:var(--a300);font-size:60px;line-height:1.1}
.eyebrow{font-weight:700;font-size:32px;letter-spacing:.12em;text-transform:uppercase;color:var(--a200)}
/* scene 3 */
.paper{background:var(--paper)}
.paper .safe{top:240px;bottom:240px;justify-content:center;gap:34px}
.logo{height:84px;align-self:flex-start}
.h3{font-family:"Fredoka",sans-serif;font-weight:700;font-size:96px;line-height:1.08;color:var(--g900)}
.h3 .hl{color:var(--g600)}
.banner{width:100%;height:520px;object-fit:cover;border-radius:40px}
.line{font-size:46px;line-height:1.45;color:var(--g900)}
.line b{color:var(--g700)}
.btn{display:inline-flex;align-self:flex-start;align-items:center;background:var(--a400);color:var(--g900);font-family:"Fredoka",sans-serif;font-weight:700;font-size:50px;padding:34px 60px;border-radius:9999px;box-shadow:0 20px 25px -5px rgba(0,0,0,.12)}
.url3{font-family:"Fredoka",sans-serif;font-weight:600;font-size:52px;color:var(--g700)}
.glow{position:absolute;width:900px;height:900px;border-radius:50%;background:radial-gradient(circle,rgba(253,230,138,.35) 0%,rgba(253,230,138,0) 65%);top:-250px;right:-300px}
</style>"""

def scenes_html(spec):
    long_date, short_date, d = nice_date(spec["classDate"])
    t = spec.get("classTime", "10:00 AM").replace("Sat ", "")
    venue, addr = spec["venueName"], spec["venueAddress"]
    street = addr.split(",")[0]
    inst = spec.get("instructor", "Jason")
    e = html.escape
    bg1 = photo(spec.get("photo")); bg1 = f'<img class="bg" src="{bg1}">' if bg1 else ""
    s1 = f"""<div class="scene" style="background:#073618">{bg1}<div class="shade"></div>
      <div class="safe center"><div class="pill">Free · in person</div>
      <div class="script">You're invited</div>
      <div class="title">Intro to <span class="hl">Gardening</span> class</div>
      <div class="when">{e(long_date)}<br>{e(t)}</div>
      <div class="where">{e(venue)}<small>{e(addr)}</small></div>
      <div class="url">learnwithyarden.com</div></div></div>"""
    checks = "".join(f'<div class="check">{e(x)}</div>' for x in spec.get("takeaways", [])[:3])
    s2 = f"""<div class="scene forest"><div class="glow"></div><div class="safe">
      <div class="eyebrow">With {e(inst)}, our instructor · every other Saturday</div>
      <div class="h2">You'll leave <span class="hl">with</span></div>{checks}
      <div class="script" style="margin-top:20px">Bring your questions about your own space</div></div></div>"""
    bn = photo(spec.get("photo2")); bn = f'<img class="banner" src="{bn}">' if bn else ""
    s3 = f"""<div class="scene paper"><div class="glow"></div><div class="safe">
      <img class="logo" src="{data_uri(LOGO)}">
      <div class="h3">Save your spot — <span class="hl">it's free</span></div>{bn}
      <div class="line"><b>{e(short_date)} · {e(t)}</b><br>{e(venue)}, {e(street)}, Alameda<br>Every other Saturday, with {e(inst)}</div>
      <div class="btn">Sign up at learnwithyarden.com</div>
      <div class="url3">Link in bio</div></div></div>"""
    return [s1, s2, s3]

def voice_line(spec):
    long_date, _, d = nice_date(spec["classDate"])
    t = spec.get("classTime", "10:00 AM").replace("Sat ", "").replace(":00", "")
    # TTS respellings (voice track only): Alameda -> Alameeda, Makerfarm -> Maker Farm, URL spelled out
    return (f"Our free, in-person Intro to Gardening class is {long_date}, at {t}, "
            f"at Bay Area Maker Farm, twenty-six thirty-one Main Street in Alameeda. "
            f"Come learn what to plant right now, how much sun and water your space needs, and leave with a plan for your own garden. "
            f"Save your spot at learn with yarden dot com. Link in bio.")

def render(spec_path, out_dir):
    spec = json.loads(pathlib.Path(spec_path).read_text())
    out = pathlib.Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    chrome = os.environ.get("CHROME_PATH") or next((c for c in ("/opt/pw-browsers/chromium", "/usr/bin/google-chrome") if os.path.exists(c)), None)
    paths = []
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": chrome} if chrome else {}), args=["--no-sandbox"])
        page = b.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
        for i, body in enumerate(scenes_html(spec), 1):
            page.set_content(f"<!DOCTYPE html><html><head><meta charset='utf-8'>{CSS}</head><body>{body}</body></html>", wait_until="networkidle")
            page.evaluate("document.fonts.ready"); page.wait_for_timeout(300)
            over = page.evaluate("() => { const s=document.querySelector('.safe'); return s.scrollHeight > s.clientHeight + 2 }")
            if over: print(f"WARNING scene {i} overflows — shorten takeaways", file=sys.stderr)
            f = out / f"scene-{i:02d}.png"; page.screenshot(path=str(f)); paths.append(str(f))
        b.close()
    (out / "voice.txt").write_text(voice_line(spec) + "\n")
    (out / "scenes.json").write_text(json.dumps({"frames": [pathlib.Path(x).name for x in paths], "seconds": SCENE_SECONDS}, indent=1) + "\n")
    return paths

if __name__ == "__main__":
    for x in render(sys.argv[1], sys.argv[2]): print(x)
