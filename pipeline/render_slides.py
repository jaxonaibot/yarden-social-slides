#!/usr/bin/env python3
"""Render a Yarden slideshow (JSON spec) into JPEGs using the brand template, in two sizes:
  out_dir/<slug>-NN.jpg       1080x1920 (9:16)  -> TikTok
  out_dir/feed/<slug>-NN.jpg  1080x1350 (4:5)   -> Instagram + Facebook feeds (9:16 gets pillarboxed there)
Any text overflow is printed as a WARNING on stderr.
(JPEG on purpose: TikTok photo posts reject PNG.)

Usage:  python3 render_slides.py spec.json out_dir/

Spec format:
{
  "slug": "2026-11-06-leggy-seedlings",
  "slides": [
    {"kind": "photo-hook", "style": "photo-card", "photo": "x.jpg", "text": "Why are my seedlings so <hl>tall and floppy</hl>?", "eyebrow": "Myth-busting"},
      SLIDE 1 STYLES (2026-12-17, Isaac: "way more random"): "style" is one of photo-bottom | photo-top | photo-card | photo-split | sticker | strip | polaroid (need "photo")
      or hero | bigword | question (no photo). bigword takes "lead" (one huge word, default = first word); question takes "lead" (script line, default "Quick question…");
      polaroid takes "caption". Without "style" the renderer picks one from the slug hash. The renderer prints "hookStyle <name>" on stderr; the task logs it and
      must not reuse a style from the last 10 days.
    {"kind": "tip",   "num": 1, "heading": "They're <hl>reaching</hl> for light", "body": "..."},
    {"kind": "list",  "heading": "...", "items": ["...", "..."]},
    {"kind": "photo", "photo": "class-01.jpg", "heading": "...", "body": "..."},
    {"kind": "cta"}
  ]
}
RULES: no "Free in-person class · Alameda, CA" pill on any slide (the class is mentioned in text and on the CTA slide instead). The Yarden wordmark appears only on the CTA slide ("brand" flags are ignored).
<hl>…</hl> marks the one highlighted phrase in a heading.

MIDDLE-SLIDE KINDS (since 2026-12-14; photos ARE allowed on middle slides — use them):
  {"kind": "tip",       "num": 1, "heading": "...", "body": "...", "photo": "x.jpg"?}        photo = half-height banner above the text
  {"kind": "step",      "num": 2, "heading": "...", "body": "...", "photo": "x.jpg"?}        like tip, labelled "Step 2"
  {"kind": "list",      "heading": "...", "items": [...]}                                      ticked list card
  {"kind": "checklist", "heading": "...", "items": [...]}                                      empty-box checklist card
  {"kind": "number",    "value": "6", "unit": "hours", "heading": "of sun a day for tomatoes", "body": "..."?, "photo": "x.jpg"?}
  {"kind": "dodont",    "heading": "...", "dont": "...", "do": "..."}                           cross card + check card
  {"kind": "myth",      "myth": "...", "truth": "...", "photo": "x.jpg"?}                        myth struck through, truth below
  {"kind": "split",     "heading": "...", "top": {"label": "Before", "text": "...", "photo": "x.jpg"?}, "bottom": {"label": "After", ...}}
  {"kind": "saying",    "text": "...", "photo": "x.jpg"}                                        one short line in script type over a full-bleed photo (our own words, never a testimonial)
  {"kind": "qa",        "question": "...", "answer": "..."?, "photo": "x.jpg"?}                 answer may be left out ("swipe for the answer"), the next slide answers
  {"kind": "photo",     "photo": "x.jpg", "heading": "...", "body": "...", "frame": "tall|short|banner|natural"}
  {"kind": "quote",     "quote": "...", "by": "..."}                                            supplied testimonials ONLY
Any middle slide may set "ground": "cream" | "sand" | "paper" | "forest" (dark green, light type) | "photo" (its photo full-bleed behind the text; needs "photo").
Body text is capped at ~25 words per slide: the renderer prints "WARNING long text" for anything over 30.
The spec's top-level "layout" names the carousel's dominant layout (before-after, big-number, do-dont, step-by-step, myth-truth, saying, checklist, qa, classic); the task logs it and avoids repeating one within 14 days.

WEEKLY TO-DO LIST (Sundays): a single-image post instead of a carousel. Spec:
{
  "slug": "2026-12-20-weekly-todo", "format": "todo",
  "week": "Dec 21 – 27",                      # the coming Monday–Sunday, as printed
  "heading": "Your Garden <hl>To-Do List</hl>",   # optional; this is the default
  "items": [ {"text": "Sow peas and fava beans", "note": "direct in beds; soak seed overnight"}, ... ],  # 5–7 items, notes optional
  "footer": "Free class every other Saturday"    # optional one-liner printed above the URL
}
Renders ONE image per size: out/<slug>-01.jpg (9:16) and out/feed/<slug>-01.jpg (4:5).
Photos are looked up in ./assets/photos/ ; a missing photo makes the slide fall back to a text card (never a stock image).
"""
import json, os, sys, re, html, base64, pathlib
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
TEMPLATE = (HERE / "template.html").read_text()
LOGO_B64 = base64.b64encode((HERE / "assets" / "yarden-logo.png").read_bytes()).decode()
LOGO_SRC = f"data:image/png;base64,{LOGO_B64}"
PHOTOS = HERE / "assets" / "photos"

WAVE = ('<svg class="wave" viewBox="0 0 1080 160" preserveAspectRatio="none">'
        '<path d="M0,80 C270,160 540,0 810,80 C945,120 1012,100 1080,80 L1080,160 L0,160 Z" fill="{fill}"/></svg>')

def hl(s):
    """Escape text but allow <hl> highlight and <b> bold markers."""
    s = html.escape(s, quote=False)
    return (s.replace("&lt;hl&gt;", '<span class="hl">').replace("&lt;/hl&gt;", "</span>")
             .replace("&lt;b&gt;", "<b>").replace("&lt;/b&gt;", "</b>"))

def brand_corner():
    """Rule: the Yarden wordmark appears only on the CTA slide. Other slides never show it."""
    return ""

def swipe(label="(Swipe left to watch)"):
    """Rule: the swipe cue appears only on slide 1, centered."""
    return f'<div class="swipe">{html.escape(label)}</div>'

def photo_tag(name, cls="photo tall", focus=None):
    p = PHOTOS / name if name else None
    if not p or not p.exists():
        return None
    mime = "image/jpeg" if p.suffix.lower() in (".jpg", ".jpeg") else "image/png"
    b = base64.b64encode(p.read_bytes()).decode()
    style = f' style="object-position:{html.escape(focus)}"' if focus else ""
    return f'<img class="{cls}" src="data:{mime};base64,{b}" alt=""{style}>'

GROUNDS = {"cream": "ground-cream", "sand": "ground-sand", "paper": "ground-paper", "forest": "ground-forest", "photo": "ground-photo"}

def ground_of(s, i):
    g = s.get("ground")
    if g == "photo" and not (s.get("photo") and (PHOTOS / s["photo"]).exists()):
        g = "forest"   # asked for a photo ground without a usable photo -> dark ground instead
    if g in GROUNDS:
        return GROUNDS[g]
    return "ground-cream" if i % 2 else "ground-sand"

def open_slide(s, i, extra=""):
    """Opens the .slide div with its ground; for ground-photo also lays the photo + shade behind the content."""
    g = ground_of(s, i)
    dark = " dark" if g in ("ground-forest", "ground-photo") else ""
    html_ = f'<div class="slide {g}{dark} {extra}">'
    if g == "ground-photo":
        html_ += photo_tag(s["photo"], "bg", s.get("focus")) + '<div class="shade"></div>'
    return html_

def banner(s):
    """Optional half-height photo banner above a slide's text (middle slides)."""
    if not s.get("photo") or ground_of(s, 0) == "ground-photo":
        return ""
    return photo_tag(s["photo"], "photo banner-half", s.get("focus")) or ""

def words(*texts):
    return sum(len(re.sub(r"<[^>]+>", "", t or "").split()) for t in texts)

HOOK_STYLES_PHOTO = ["photo-bottom", "photo-top", "photo-card", "photo-split", "sticker", "strip", "polaroid"]
HOOK_STYLES_PLAIN = ["hero", "bigword", "question"]
HOOK_STYLES = HOOK_STYLES_PHOTO + HOOK_STYLES_PLAIN
SWIPE_BY_STYLE = {"photo-top": "(Swipe →)", "photo-card": "(Keep swiping)", "question": "(Swipe for the answer)", "bigword": "(Swipe →)",
                  "sticker": "(Keep swiping)", "strip": "(Swipe left to watch)", "polaroid": "(Swipe →)"}

def hook_style(s, spec_slug=""):
    """Slide 1 style: spec "style" wins; otherwise a deterministic pick from the slug so no two days look alike by accident."""
    st = s.get("style")
    has_photo = bool(s.get("photo") and (PHOTOS / s["photo"]).exists())
    pool = HOOK_STYLES if has_photo else HOOK_STYLES_PLAIN
    if st in HOOK_STYLES_PHOTO and not has_photo:
        print(f"WARNING hook style {st} needs a photo; falling back", file=sys.stderr); st = None
    if st not in pool:
        import hashlib
        st = pool[int(hashlib.md5((spec_slug or s.get("text", "")).encode()).hexdigest(), 16) % len(pool)]
    return st

def _hook_bits(s):
    script = f'<div class="script">{hl(s["script"])}</div>' if s.get("script") else ""
    eyebrow = f'<div class="eyebrow">{hl(s["eyebrow"])}</div>' if s.get("eyebrow") else ""
    size = "hook sm" if len(s["text"]) > 60 else "hook"
    return script, eyebrow, size

def slide_hook(s, i, n):
    """Slide 1 without a photo (style hero | bigword | question)."""
    st = hook_style(s, s.get("_slug", ""))
    if st in HOOK_STYLES_PHOTO:
        st = "hero"
    return HOOK_RENDER[st](s)

def slide_photo_hook(s, i, n):
    """Slide 1 with a library photo; style chosen by hook_style()."""
    if photo_tag(s.get("photo"), "bg", s.get("focus")) is None:
        return slide_hook(s, i, n)
    return HOOK_RENDER[hook_style(s, s.get("_slug", ""))](s)

def hook_hero(s):
    script, eyebrow, size = _hook_bits(s)
    return f"""<div class="slide ground-hero"><div class="glow-amber"></div><div class="glow-sky"></div>
      <div class="safe"><div class="stack">{eyebrow}{script}<div class="{size}">{hl(s["text"])}</div></div></div>
      {swipe()}</div>"""

def hook_photo_bottom(s):
    img = photo_tag(s["photo"], "bg", s.get("focus")); script, eyebrow, size = _hook_bits(s)
    return f"""<div class="slide photo-hook">{img}<div class="shade"></div>
      <div class="safe"><div class="stack">{eyebrow}{script}<div class="{size}">{hl(s["text"])}</div></div></div>
      {swipe()}</div>"""

def hook_photo_top(s):
    img = photo_tag(s["photo"], "bg", s.get("focus")); script, eyebrow, size = _hook_bits(s)
    return f"""<div class="slide photo-hook hook-top">{img}<div class="shade"></div>
      <div class="safe"><div class="stack">{eyebrow}<div class="{size}">{hl(s["text"])}</div>{script}</div></div>
      {swipe(SWIPE_BY_STYLE["photo-top"])}</div>"""

def hook_photo_card(s):
    img = photo_tag(s["photo"], "bg", s.get("focus")); script, eyebrow, size = _hook_bits(s)
    return f"""<div class="slide photo-hook hook-card">{img}<div class="shade light"></div>
      <div class="safe"><div class="stack"><div class="hook-cardbox">{eyebrow}<div class="{size}">{hl(s["text"])}</div>{script}</div></div></div>
      {swipe(SWIPE_BY_STYLE["photo-card"])}</div>"""

def hook_photo_split(s):
    img = photo_tag(s["photo"], "photo split-top", s.get("focus")); script, eyebrow, size = _hook_bits(s)
    return f"""<div class="slide ground-cream hook-split">{img}
      <div class="safe"><div class="stack">{eyebrow}<div class="{size}">{hl(s["text"])}</div>{script}</div></div>
      {swipe()}</div>"""

def hook_sticker(s):
    img = photo_tag(s["photo"], "bg", s.get("focus")); script, eyebrow, size = _hook_bits(s)
    return f"""<div class="slide photo-hook hook-sticker">{img}<div class="shade light"></div>
      <div class="safe"><div class="stack">{script}<div class="sticker"><div class="{size}">{hl(s["text"])}</div></div>{eyebrow}</div></div>
      {swipe(SWIPE_BY_STYLE["sticker"])}</div>"""

def hook_strip(s):
    img = photo_tag(s["photo"], "photo strip-band", s.get("focus")); script, eyebrow, size = _hook_bits(s)
    pill = f'<div class="pill">{hl(s["eyebrow"])}</div>' if s.get("eyebrow") else ""
    return f"""<div class="slide ground-forest dark hook-strip">
      <div class="safe"><div class="stack">{script}<div class="{size}">{hl(s["text"])}</div>{img}{pill}</div></div>
      {swipe(SWIPE_BY_STYLE["strip"])}</div>"""

def hook_polaroid(s):
    img = photo_tag(s["photo"], "polaroid-img", s.get("focus")); script, eyebrow, size = _hook_bits(s)
    cap = s.get("caption") or s.get("eyebrow") or ""
    return f"""<div class="slide ground-sand hook-polaroid"><div class="glow-amber"></div>
      <div class="safe"><div class="stack"><div class="{size}">{hl(s["text"])}</div>
      <div class="polaroid">{img}<div class="polaroid-cap">{hl(cap)}</div></div></div></div>
      {swipe(SWIPE_BY_STYLE["polaroid"])}</div>"""

def hook_bigword(s):
    """One huge lead word (spec "lead", else the first word of the text) above the hook line."""
    script, eyebrow, size = _hook_bits(s)
    lead = s.get("lead") or re.sub(r"<[^>]+>", "", s["text"]).split()[0].strip(".,!?")
    return f"""<div class="slide ground-forest dark hook-bigword"><div class="glow-amber"></div>
      <div class="safe"><div class="stack">{eyebrow}<div class="bigword">{hl(lead)}</div><div class="hook sm">{hl(s["text"])}</div>{script}</div></div>
      {swipe(SWIPE_BY_STYLE["bigword"])}</div>"""

def hook_question(s):
    script, eyebrow, size = _hook_bits(s)
    lead = s.get("lead") or "Quick question…"
    return f"""<div class="slide ground-paper hook-question"><div class="glow-sky"></div><div class="qmark">?</div>
      <div class="safe"><div class="stack"><div class="script">{hl(lead)}</div><div class="{size}">{hl(s["text"])}</div>{eyebrow}</div></div>
      {swipe(SWIPE_BY_STYLE["question"])}</div>"""

HOOK_RENDER = {"hero": hook_hero, "photo-bottom": hook_photo_bottom, "photo-top": hook_photo_top, "photo-card": hook_photo_card,
               "photo-split": hook_photo_split, "sticker": hook_sticker, "strip": hook_strip, "polaroid": hook_polaroid,
               "bigword": hook_bigword, "question": hook_question}

def slide_tip(s, i, n, label=None):
    if s.get("num") is not None:
        num = f'<div class="step-label">Step {s["num"]}</div>' if label == "step" else f'<div class="num">{s["num"]}</div>'
    else:
        num = ""
    body = f'<div class="body">{hl(s["body"])}</div>' if s.get("body") else ""
    return f'''{open_slide(s, i)}<div class="safe vc">{banner(s)}{num}
      <div class="stack"><div class="heading">{hl(s["heading"])}</div><div class="divider"></div>{body}</div></div></div>'''

def slide_step(s, i, n):
    return slide_tip(s, i, n, label="step")

def slide_checklist(s, i, n):
    rows = "".join(f'<div class="todo-item"><div class="todo-box"></div><div class="todo-text"><div class="todo-main">{hl(t)}</div></div></div>' for t in s["items"])
    return f'''{open_slide(s, i)}<div class="safe vc">
      <div class="stack"><div class="heading">{hl(s["heading"])}</div><div class="divider"></div>
      <div class="card todo-card">{rows}</div></div></div></div>'''

def slide_number(s, i, n):
    unit = f'<div class="big-unit">{hl(s["unit"])}</div>' if s.get("unit") else ""
    body = f'<div class="body">{hl(s["body"])}</div>' if s.get("body") else ""
    return f'''{open_slide(s, i)}<div class="safe vc">{banner(s)}
      <div class="stack"><div class="big-row"><div class="big-number">{hl(s["value"])}</div>{unit}</div>
      <div class="heading sm">{hl(s["heading"])}</div>{body}</div></div></div>'''

def slide_dodont(s, i, n):
    heading = f'<div class="heading sm">{hl(s["heading"])}</div>' if s.get("heading") else ""
    return f'''{open_slide(s, i)}<div class="safe vc">
      <div class="stack">{heading}
      <div class="card-dont"><div class="mark">✗</div><div class="dd-text"><div class="dd-label">Don't</div>{hl(s["dont"])}</div></div>
      <div class="card-do"><div class="mark">✓</div><div class="dd-text"><div class="dd-label">Do</div>{hl(s["do"])}</div></div>
      </div></div></div>'''

def slide_myth(s, i, n):
    return f'''{open_slide(s, i)}<div class="safe vc">{banner(s)}
      <div class="stack"><div class="eyebrow">Myth</div><div class="myth-text">{hl(s["myth"])}</div>
      <div class="divider"></div><div class="eyebrow truth">Truth</div><div class="heading sm">{hl(s["truth"])}</div></div></div></div>'''

def slide_split(s, i, n):
    def panel(p, cls):
        img = photo_tag(p.get("photo"), "photo panel-photo", p.get("focus")) if p.get("photo") else None
        return f'''<div class="panel {cls}">{img or ""}<div class="panel-label">{hl(p["label"])}</div><div class="panel-text">{hl(p["text"])}</div></div>'''
    heading = f'<div class="heading sm">{hl(s["heading"])}</div>' if s.get("heading") else ""
    return f'''{open_slide(s, i)}<div class="safe vc"><div class="stack split">{heading}
      {panel(s["top"], "panel-top")}{panel(s["bottom"], "panel-bottom")}</div></div></div>'''

def slide_saying(s, i, n):
    s = {**s, "ground": "photo"}
    if not (s.get("photo") and (PHOTOS / s["photo"]).exists()):
        s["ground"] = "forest"
    return f'''{open_slide(s, i, "saying")}<div class="safe vc center">
      <div class="stack"><div class="saying-text">{hl(s["text"])}</div></div></div></div>'''

def slide_qa(s, i, n):
    answer = (f'<div class="divider"></div><div class="eyebrow">Answer</div><div class="body">{hl(s["answer"])}</div>' if s.get("answer")
              else '<div class="divider"></div><div class="eyebrow">Swipe for the answer →</div>')
    return f'''{open_slide(s, i)}<div class="safe vc">{banner(s)}
      <div class="stack"><div class="eyebrow">Question</div><div class="heading">{hl(s["question"])}</div>{answer}</div></div></div>'''

def slide_list(s, i, n):
    items = "".join(f'<div class="check">{hl(t)}</div>' for t in s["items"])
    return f'''{open_slide(s, i)}<div class="safe vc">
      <div class="stack"><div class="heading">{hl(s["heading"])}</div><div class="divider"></div>
      <div class="card"><div class="stack">{items}</div></div></div></div></div>'''

def slide_photo(s, i, n):
    cls = {"tall": "photo tall", "short": "photo short", "banner": "photo banner", "natural": "photo natural"}[s.get("frame", "tall")]
    img = photo_tag(s.get("photo"), cls, s.get("focus"))
    if img is None:            # no photo available -> text card, never a stock/generated image
        return slide_tip({**s, "num": s.get("num")}, i, n)
    body = f'<div class="body">{hl(s["body"])}</div>' if s.get("body") else ""
    return f'''{open_slide({**s, "ground": s.get("ground", "paper")}, i)}<div class="safe vc">
      <div class="stack"><div class="heading">{hl(s["heading"])}</div>{img}{body}</div></div></div>'''

def slide_quote(s, i, n):
    """A supplied testimonial, verbatim. Only use text Isaac supplied; never invent quotes."""
    heading = s.get("heading", "In Their <hl>Words</hl>")
    return f'''<div class="slide ground-sand"><div class="safe vc">
      <div class="stack"><div class="heading">{hl(heading)}</div>
      <div class="card-warm"><div class="quote-mark">“</div><div class="quote">{hl(s["quote"])}</div>
      <div class="quote-by">— {hl(s["by"])}</div></div></div></div>
      {brand_corner() if s.get("brand", True) else ""}</div>'''

def clean_cta_body(b):
    """The CTA slide already prints the URL; strip any 'learnwithyarden.com' / 'link in bio' / 'register at' phrasing from the body."""
    b = re.sub(r"\s*\(?(link in (our )?bio|link in profile)\)?[.!]?", "", b, flags=re.I)
    b = re.sub(r"\s*(register|sign up|save your spot)( for free| free)?( today)? at (learnwithyarden\.com|the link[^.]*)[.!]?", "", b, flags=re.I)
    b = re.sub(r"\s*\(?(at )?learnwithyarden\.com\)?[.!]?", "", b, flags=re.I)
    return re.sub(r"\s{2,}", " ", b).strip()

def slide_cta(s, i, n):
    img = photo_tag(s.get("photo"), "photo short", s.get("focus"))
    heading = s.get("heading", "Come Learn With Us <hl>In Person</hl>")
    body = clean_cta_body(s.get("body", "A <b>free</b>, in-person gardening class with Jason, every two weeks at Makerfarm in Alameda. "
                         "Bring your questions about your own yard, balcony or raised bed."))
    return f'''<div class="slide ground-paper"><div class="glow-amber"></div><div class="safe vc">
      <img class="logo" src="{LOGO_SRC}" alt="Yarden" style="align-self:flex-start">
      <div class="stack" style="margin-top:48px"><div class="script">Hey there!</div>
      <div class="heading">{hl(heading)}</div>{img or ""}<div class="body">{hl(body)}</div>
      <div class="cta-line">Save your spot — <span class="hl">it's free</span></div><div class="url">learnwithyarden.com</div></div></div>
      {WAVE.format(fill="#d1fae0")}</div>'''

def slide_todo(spec):
    """Sunday single-image post: the week's garden to-do list. Wordmark + URL are allowed (it is the only slide)."""
    items = spec["items"]
    assert 5 <= len(items) <= 7, "A to-do list needs 5-7 items"
    rows = ""
    for it in items:
        if isinstance(it, str):
            it = {"text": it}
        note = f'<div class="todo-note">{hl(it["note"])}</div>' if it.get("note") else ""
        rows += f'<div class="todo-item"><div class="todo-box"></div><div class="todo-text"><div class="todo-main">{hl(it["text"])}</div>{note}</div></div>'
    heading = spec.get("heading", "Your Garden <hl>To-Do List</hl>")
    eyebrow = spec.get("eyebrow", "This week in the garden · Alameda, zone 10a")
    footer = spec.get("footer", "Free in-person class every other Saturday")
    return f'''<div class="slide ground-cream todo"><div class="glow-amber"></div><div class="safe">
      <div class="stack todo-head"><div class="eyebrow">{hl(eyebrow)}</div><div class="heading">{hl(heading)}</div>
      <div class="script">{hl(spec["week"])}</div></div>
      <div class="card todo-card">{rows}</div>
      <div class="todo-foot"><img class="logo" src="{LOGO_SRC}" alt="Yarden"><div class="todo-foot-text">{hl(footer)} · <b>learnwithyarden.com</b></div></div>
      </div></div>'''

RENDER = {"hook": slide_hook, "photo-hook": slide_photo_hook, "tip": slide_tip, "step": slide_step, "list": slide_list, "checklist": slide_checklist,
          "number": slide_number, "dodont": slide_dodont, "myth": slide_myth, "split": slide_split, "saying": slide_saying, "qa": slide_qa,
          "photo": slide_photo, "quote": slide_quote, "cta": slide_cta}
WORD_CAP = 30   # body copy per middle slide; the runbook asks for ~25

def long_text_warnings(slides):
    out = []
    for k, sl in enumerate(slides[1:-1], 1):
        w = words(sl.get("body"), sl.get("answer"), sl.get("truth"), sl.get("myth"), sl.get("dont"), sl.get("do"),
                  sl.get("top", {}).get("text"), sl.get("bottom", {}).get("text"), *sl.get("items", []))
        if w > WORD_CAP:
            out.append(f"WARNING long text slide {k+1}: {w} words (cap {WORD_CAP}) — one idea per slide, cut it down")
    return out

# Two output formats from one spec:
#   story -> 1080x1920 (9:16) in out_dir/        : TikTok
#   feed  -> 1080x1350 (4:5)  in out_dir/feed/   : Instagram + Facebook (their feeds cap portrait at 4:5;
#            a 9:16 image is shown pillarboxed with white bars on both sides)
FORMATS = {"story": (1920, ""), "feed": (1350, "feed")}

OVERFLOW_JS = """() => {
  const H = document.querySelector('.slide').getBoundingClientRect().height, W = 1080, bad = [];
  document.querySelectorAll('.safe .stack, .safe .stack > *, .swipe, .todo-card, .todo-foot').forEach(el => {
    const r = el.getBoundingClientRect();
    const lim = (H > 1400 && el.closest('.todo')) ? 1620 : H;
    if (r.top < 0 || r.bottom > lim || r.left < 0 || r.right > W) bad.push(el.className + ' ' + Math.round(r.top) + '..' + Math.round(r.bottom));
  });
  const sw = document.querySelector('.swipe'), st = document.querySelector('.safe .stack');
  if (sw && st && st.getBoundingClientRect().bottom > sw.getBoundingClientRect().top) bad.push('text overlaps swipe cue');
  return bad;
}"""

def render(spec_path, out_dir, formats=("story", "feed")):
    spec = json.loads(pathlib.Path(spec_path).read_text())
    todo = spec.get("format") == "todo"
    if todo:
        slides = [spec]   # one image: the whole spec is the slide
    else:
        slides = spec["slides"]
        assert 5 <= len(slides) <= 7, "A slideshow must have 5-7 slides"
        for k, sl in enumerate(slides[1:-1], 1):
            assert sl["kind"] != "photo-hook", f"slide {k+1}: photo-hook is only allowed as slide 1"
        for w in long_text_warnings(slides):
            print(w, file=sys.stderr)
        assert slides[0]["kind"] in ("hook", "photo-hook") and slides[-1]["kind"] == "cta", "Slide 1 must be a hook, last slide the CTA"
        slides[0]["_slug"] = spec.get("slug", "")
        print(f"hookStyle {hook_style(slides[0], spec.get('slug', ''))}", file=sys.stderr)
    out = pathlib.Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    paths = []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH", "/usr/bin/google-chrome"), args=["--no-sandbox"])
        for fmt in formats:
            height, cls = FORMATS[fmt]
            dest = out / "feed" if fmt == "feed" else out
            dest.mkdir(parents=True, exist_ok=True)
            page = browser.new_page(viewport={"width": 1080, "height": height}, device_scale_factor=1)
            tpl = TEMPLATE.replace('<html lang="en">', f'<html lang="en" class="{cls}">') if cls else TEMPLATE
            for i, s in enumerate(slides):
                body = slide_todo(s) if todo else RENDER[s["kind"]](s, i, len(slides))
                page.set_content(tpl.replace("<!-- SLIDE_CONTENT -->", body), wait_until="networkidle")
                page.evaluate("document.fonts.ready")
                page.wait_for_timeout(300)
                for problem in page.evaluate(OVERFLOW_JS):
                    print(f"WARNING overflow [{fmt}] slide {i+1}: {problem}", file=sys.stderr)
                # JPEG, not PNG: TikTok's photo-post API accepts only JPEG/WebP (PNG hangs in "processing"); IG/FB take JPEG fine.
                f = dest / f"{spec['slug']}-{i+1:02d}.jpg"
                page.screenshot(path=str(f), type="jpeg", quality=92)
                paths.append(str(f))
            page.close()
        browser.close()
    return paths

if __name__ == "__main__":
    for pth in render(sys.argv[1], sys.argv[2]):
        print(pth)
