#!/usr/bin/env python3
"""Class INVITE video (Isaac, 2026-12-17): the Tuesday before each free class, a 15–20 s faceless film
made of three designed scenes (Yarden design system "Shapes" arrangements: Banner, Scatter, Target on light grounds) + one voice line + background music, staged like the Mon/Wed/Fri films.
This script renders the SCENES (PNG frames) and writes the voice line; build_invite.py turns them into the MP4.

Usage:  python3 render_invite.py spec.json out_dir/
Writes  out_dir/scene-01.png, scene-02.png, scene-03.png (1080x1920), out_dir/voice.txt, out_dir/scenes.json

spec.json:
{
  "slug": "2027-01-12-class-invite", "format": "invite", "date": "2027-01-12",
  "classDate": "2027-01-16", "classTime": "10:00 AM", "instructor": "Jason",
  "venueName": "Bay Area Makerfarm", "venueAddress": "2631 Main St, Alameda, CA 94501",
  "photo": "bed-02-three-beds-red-shed-kale-chard.jpg",        # scene 1 round photo disc (our own photo, no people)
  "photo2": "harvest-03-carrots-beets-chard-tomatoes.jpg",      # scene 3 round photo disc (optional)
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
SCENE_SECONDS = [9.0, 8.0, 8.0]   # 23.8 s film: the voice line runs ~22 s (af_heart 0.98 + 0.4 s sentence pauses; Mac test, 2026-12-17)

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
/* Yarden design system tokens + the "Shapes" component (soft rings and discs behind hero copy on a light ground;
   no gradients, shadows or blur on the shapes; one amber accent per arrangement; rings >= 200px). 2026-12-17 */
:root{--g50:#ecfdf3;--g100:#d1fae0;--g200:#a7f3c4;--g500:#16a34a;--g600:#0f7a36;--g700:#0c5f2b;--g900:#073618;
 --a100:#fef3c7;--a400:#fbbf24;--paper:#fefcf7;--sand-light:#fff8ee;--white:#fff}
*{box-sizing:border-box;margin:0;padding:0}html,body{width:1080px;height:1920px;overflow:hidden}
body{font-family:"Nunito",sans-serif;color:var(--g900);-webkit-font-smoothing:antialiased}
.scene{position:relative;width:1080px;height:1920px;overflow:hidden;background:var(--paper)}
.scene.cream{background:var(--sand-light)}.scene.mint{background:var(--g50)}
.y-shapes{position:absolute;inset:0;pointer-events:none;overflow:hidden}
.y-shape{position:absolute;border-radius:9999px}
.y-shape--ring{background:transparent;border-style:solid}
.y-shape--mint{background:var(--g100)}.y-shape--mint.y-shape--ring{background:transparent;border-color:var(--g100)}
.y-shape--leaf{background:var(--g200)}
.y-shape--butter{background:var(--a100)}.y-shape--butter.y-shape--ring{background:transparent;border-color:var(--a100)}
.y-shape--amber{background:var(--a400)}.y-shape--amber.y-shape--ring{background:transparent;border-color:var(--a400)}
.y-shape--green{background:var(--g500)}
/* copy column: 40px+ clear of every shape */
.safe{position:absolute;left:96px;right:96px;top:250px;bottom:250px;display:flex;flex-direction:column;justify-content:center;gap:34px}
.center{align-items:center;text-align:center}
.label{display:inline-flex;align-self:center;font-family:"Fredoka",sans-serif;font-weight:600;font-size:34px;letter-spacing:.1em;text-transform:uppercase;color:var(--g700);background:var(--white);border-radius:9999px;padding:16px 40px;border:3px solid var(--g100)}
.script{font-family:"Caveat",cursive;font-size:80px;line-height:1;color:var(--g600)}
.title{font-family:"Fredoka",sans-serif;font-weight:700;font-size:124px;line-height:1.05;letter-spacing:-.025em;color:var(--g900)}
.title span{color:var(--g500)}
.when{font-family:"Fredoka",sans-serif;font-weight:700;font-size:74px;line-height:1.15;color:var(--g900)}
.where{font-size:44px;line-height:1.4;color:var(--g700);font-weight:700}
.where small{display:block;font-weight:400;font-size:40px}
.url{font-family:"Fredoka",sans-serif;font-weight:600;font-size:48px;color:var(--g600)}
.photo-disc{width:360px;height:360px;border-radius:9999px;object-fit:cover;align-self:center;border:14px solid var(--white)}
/* 1 · Banner (portrait): two mint rings off the top corners, butter disc, green hill from the bottom, one amber ring */
.banner .s1{width:640px;height:640px;border-width:100px;left:-240px;top:-300px}
.banner .s2{width:200px;height:200px;right:150px;top:150px}
.banner .s3{width:560px;height:560px;border-width:90px;right:-180px;top:-280px}
.banner .s4{width:600px;height:600px;border-width:100px;right:-225px;bottom:-325px}
.banner .s5{width:1500px;height:620px;left:-400px;bottom:-440px;border-radius:50%}
/* 2 · Scatter: discs only, three sizes, no rings; mint, leaf, butter and ONE small amber dot */
.scatter .s1{width:350px;height:350px;left:-100px;top:-125px}
.scatter .s2{width:140px;height:140px;left:210px;bottom:170px}
.scatter .s3{width:240px;height:240px;left:620px;top:-75px}
.scatter .s4{width:100px;height:100px;right:120px;bottom:300px}
.scatter .s5{width:500px;height:500px;right:-300px;top:560px}
.scatter .s6{width:180px;height:180px;right:280px;bottom:-60px}
.scatter .s7{width:260px;height:260px;left:-80px;bottom:420px}
.h2{font-family:"Fredoka",sans-serif;font-weight:700;font-size:100px;line-height:1.08;color:var(--g900)}
.h2 span{color:var(--g500)}
.check{display:flex;gap:28px;align-items:flex-start;font-size:50px;line-height:1.35;color:var(--g900);font-weight:700}
.check::before{content:"✓";flex:none;width:72px;height:72px;border-radius:9999px;background:var(--g100);color:var(--g700);font-family:"Fredoka",sans-serif;font-weight:700;font-size:46px;display:flex;align-items:center;justify-content:center;margin-top:2px}
.eyebrow{font-weight:700;font-size:28px;letter-spacing:.12em;text-transform:uppercase;color:var(--g600)}
/* 3 · Target: three concentric rings (mint, butter, mint) off the right edge, amber disc at the centre; points at the button */
.target .s1{width:1300px;height:1300px;border-width:100px;right:-550px;top:-350px}
.target .s2{width:900px;height:900px;border-width:100px;right:-350px;top:-150px}
.target .s3{width:500px;height:500px;border-width:100px;right:-150px;top:50px}
.target .s4{width:160px;height:160px;right:20px;top:220px}
.target .safe{top:480px;bottom:160px;justify-content:center;gap:28px}
.logo{height:84px;align-self:flex-start}
.h3{font-family:"Fredoka",sans-serif;font-weight:700;font-size:98px;line-height:1.05;letter-spacing:-.02em;color:var(--g900)}
.h3 span{color:var(--g500)}
.line{font-size:46px;line-height:1.45;color:var(--g900)}
.line b{color:var(--g700)}
.btn{display:inline-flex;align-self:flex-start;align-items:center;background:var(--a400);color:var(--g900);font-family:"Fredoka",sans-serif;font-weight:700;font-size:50px;padding:34px 60px;border-radius:9999px}
.url3{font-family:"Fredoka",sans-serif;font-weight:600;font-size:48px;color:var(--g700)}
</style>"""

def scenes_html(spec):
    long_date, short_date, d = nice_date(spec["classDate"])
    t = spec.get("classTime", "10:00 AM").replace("Sat ", "")
    venue, addr = spec["venueName"], spec["venueAddress"]
    street = addr.split(",")[0]
    inst = spec.get("instructor", "Jason")
    e = html.escape
    p1 = photo(spec.get("photo")); p1 = f'<img class="photo-disc" src="{p1}">' if p1 else ""
    # Scene 1 · Banner arrangement on paper
    s1 = f"""<div class="scene banner"><div class="y-shapes" aria-hidden="true">
      <div class="y-shape y-shape--ring y-shape--mint s1"></div><div class="y-shape y-shape--butter s2"></div>
      <div class="y-shape y-shape--ring y-shape--mint s3"></div><div class="y-shape y-shape--green s5"></div>
      <div class="y-shape y-shape--ring y-shape--amber s4"></div></div>
      <div class="safe center"><div class="label">Free · in person</div>
      <div class="script">You're invited</div>
      <div class="title">Intro to <span>Gardening</span> class</div>{p1}
      <div class="when">{e(long_date)}<br>{e(t)}</div>
      <div class="where">{e(venue)}<small>{e(addr)}</small></div>
      <div class="url">learnwithyarden.com</div></div></div>"""
    checks = "".join(f'<div class="check">{e(x)}</div>' for x in spec.get("takeaways", [])[:3])
    # Scene 2 · Scatter arrangement on green-50
    s2 = f"""<div class="scene mint scatter"><div class="y-shapes" aria-hidden="true">
      <div class="y-shape y-shape--mint s1"></div><div class="y-shape y-shape--butter s2"></div>
      <div class="y-shape y-shape--leaf s3"></div><div class="y-shape y-shape--amber s4"></div>
      <div class="y-shape y-shape--mint s5"></div><div class="y-shape y-shape--butter s6"></div>
      <div class="y-shape y-shape--leaf s7"></div></div><div class="safe">
      <div class="eyebrow">With {e(inst)}, our instructor · every other Sat</div>
      <div class="h2">You'll leave <span>with</span></div>{checks}
      <div class="script" style="margin-top:16px">Bring your questions about your own space</div></div></div>"""
    p2 = photo(spec.get("photo2")); p2 = f'<img class="photo-disc" style="align-self:flex-start;width:320px;height:320px" src="{p2}">' if p2 else ""
    # Scene 3 · Target arrangement on sand-light: the rings point at the sign-up button
    s3 = f"""<div class="scene cream target"><div class="y-shapes" aria-hidden="true">
      <div class="y-shape y-shape--ring y-shape--mint s1"></div><div class="y-shape y-shape--ring y-shape--butter s2"></div>
      <div class="y-shape y-shape--ring y-shape--mint s3"></div><div class="y-shape y-shape--amber s4"></div></div><div class="safe">
      <img class="logo" src="{data_uri(LOGO)}">
      <div class="h3">Save your spot —<br><span>it's free</span></div>{p2}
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
