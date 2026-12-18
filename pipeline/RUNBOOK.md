# Yarden Social Pipeline — Runbook

Daily photo-carousel posts for TikTok, Facebook, Instagram via Buffer. Single goal: registrations for the free in-person class at learnwithyarden.com.

## The class (describe it exactly like this)
- Free. In person. Every two weeks. Taught by Jason, a master gardener. At Makerfarm in Alameda, CA.
- Attendees learn the fundamentals — soil, water, sunlight, what to plant and when — and leave with a plan for their own yard, balcony, or raised bed.
- Live Q&A about the attendee's specific space and our local climate. Not a pre-recorded course.
- Do NOT invent other curriculum details. Do NOT mention: prices, the e-book, 1:1 coaching, the masterclass, discount codes.

## Audience & tone
Home gardeners and would-be gardeners, 25–65, in/around Alameda (zone 10a): first-time homeowners, renters with balconies, parents, retirees. Many are overwhelmed by conflicting advice, embarrassed about dead plants, or suspicious that "free" means a pitch.
Voice: warm, encouraging, down-to-earth, practical — a knowledgeable neighbor, not a lecturer. Write to **you**, from **we**, with contractions. Never shame, never gatekeep, never imply you need expensive gear or a big yard. No promises; say "most beginners find…" / "a simple rule that helps…".

## Pillars (rotate; max 2 days in a row per pillar; no topic/hook repeats within 30 days)
1. **tips** — soil, watering, sunlight, containers vs in-ground, raised beds, common mistakes, cheap starter setups
2. **seasonal** — what to sow / transplant / harvest THIS month in zone 10a (use config/calendar; say "in our area"; never state planting dates as universal)
3. **pov** — relatable hooks gardeners recognize
4. **myth** — quick diagnosis of a common problem + the real fix (identification + organic/cultural fixes only)
5. **class-preview** — what the class is, who it's for, what you leave with (use class/Jason photos + supplied testimonials)

## Sunday: weekly garden to-do list (Isaac, 2026-12-14)
Every Sunday the one post is a single-image checklist for the coming Monday–Sunday, not a carousel (`"format": "todo"` spec; see render_slides.py). 5–7 concrete, dated-to-this-week tasks for zone 10a / Alameda drawn from config/calendar plus upkeep (sow, transplant, harvest, mulch, watering, pruning, weeding, compost); organic only; no product names. "text" ≤ 34 characters, "note" ≤ 48. The image carries the Yarden wordmark, the class line and the URL in its footer; captions carry the link-in-bio CTA. Both sizes are rendered and posted like any other day (TikTok 9:16, Instagram + Facebook 4:5), as drafts due noon.

## Slide rules
- Two sizes are rendered from every spec: **1080×1920 (9:16) for TikTok** and **1080×1350 (4:5) for Instagram + Facebook** (out/feed/). IG/FB feeds cap portrait images at 4:5 — a 9:16 image shows up shrunk with white bars on both sides, so never send the 9:16 set to them.
- Carousels (every day but Sunday): 5–7 slides. Slide 1 = hook that works with no caption. Last slide = soft CTA. The template prints "Save your spot — it's free" and "learnwithyarden.com" on the CTA slide, so the CTA body must NOT repeat the URL, "link in bio", or "register at…" — it describes the class in 1–2 sentences and stops. (Captions still say "link in bio".)
- **Variety (Isaac, 2026-12-14).** Middle slides rotate through layouts — before-after (`split`), big-number (`number`), do-dont (`dodont`), step-by-step (`step` + photos), myth-truth (`myth`), saying (`saying`), checklist (`checklist`), qa (`qa`), classic (`tip`/`list`) — with the spec's top-level `layout` logged on each post; no layout repeats within 14 days. At least two middle slides carry a library photo (banner, split panel or full-bleed `"ground": "photo"`). At least one middle slide uses a `forest` or `photo` ground; never the same ground three slides running. One idea per slide: body copy ≤ 25 words (renderer warns above 30), headings under 8 words. Slide kinds and fields are documented at the top of render_slides.py.
- Large type, high contrast, content inside the safe zone (template handles it). Nothing that looks tappable — no buttons.
- The swipe cue "(SWIPE LEFT TO WATCH)" appears centered on slide 1 only; no cue on any other slide (template enforces this).
- Slide text must never overlap the swipe cue. The template reserves a strip above it; keep hook text under ~90 characters so nothing overflows into that strip. After rendering, check slide 1 and any dense slide.
- No "Free in-person class · Alameda, CA" pill/badge on any slide. Mention the class in slide text or on the CTA slide instead.
- The Yarden wordmark appears ONLY on the CTA (last) slide. Middle slides carry no logo; a class mention in the text is fine.
- SLIDE 1 VARIETY (Isaac, 2026-12-17): ten hook styles in render_slides.py (photo-bottom, photo-top, photo-card, photo-split, sticker, strip, polaroid; hero, bigword, question). Slide 1 sets "style"; the task picks at random among styles not used in the last 10 days and logs `hookStyle`. The hook WORDING also rotates by shape (`hookForm`: question, bold-claim, number, pov, callout, stop, you-statement, mini-story, contrast; no repeat within 7 days) and the eyebrow varies (pillar / month / place / none). The swipe cue wording varies by style; it is still on slide 1 only.
- DEFAULT TO PHOTOS: slide 1 should be a "photo-hook" using a library photo whenever any photo plausibly fits the topic (match on tags, crops, season, or just "a real Yarden bed/harvest"); use the plain gradient hook only when nothing in the library suits. The CTA slide should normally carry a "Gardening Instructor" photo of Jason (rotate among the four). Vary which photos are used across days.
- Photos: only from assets/photos (photos.json). Caption a photo only as its "subject" says. stockLike photos are never "our garden". Never generate or pull images and present them as ours.

## Image sizes & hosting (do this every run)
`render_slides.py` writes two sets: `out/<slug>-NN.jpg` (1080×1920, 9:16 → TikTok) and `out/feed/<slug>-NN.jpg` (1080×1350, 4:5 → Instagram + Facebook).
- Host BOTH: 9:16 files in `slides/YYYY-MM-DD/`, 4:5 files in `slides/YYYY-MM-DD/feed/` (same file names). Verify every URL of both sets returns 200 image/jpeg.
- urls.json: `{"urls": [9:16 URLs], "feedUrls": [4:5 URLs]}`, both in slide order. (If feedUrls is left out, publish_buffer.py looks for the `feed/` copies itself; a non-null `"warning"` in its output means IG/FB got 9:16 images.)
- Check slide 1 and the CTA slide of both sets; a "WARNING overflow" line from the renderer means shorten that slide.
- Log `feedSlideUrls` alongside `slideUrls` in posts/YYYY-MM-DD.
- If the repo clone is on a detached HEAD, push with `git push origin HEAD:main`.

## Accuracy guardrails
- No made-up statistics, testimonials, student quotes, or harvest results.
- Seasonal advice must be correct for today's date in zone 10a / Alameda; flag region-dependence.
- VIDEOS DO NOT ASSUME A REGION (Isaac, 2026-12-18): in Lemo films, never say "in our area", "in December" or name the Bay Area / Alameda / zone 10a in the narration or on-screen text. If a season is needed say "In wintertime …" (or spring/summer/fall). Location appears only on the end card / class line and in caption hashtags. Carousels and the Sunday to-do list keep their local, month-specific framing.
- **Organic only, always.** Never recommend a pesticide, herbicide, fungicide or synthetic fertilizer — not by product, not by category ("a copper spray", "a systemic", "a weed killer"), not as a last resort. Pest, disease and weed answers are limited to: identification, hand-picking, water spray, barriers and netting, row cover, airflow and watering changes, pruning out, crop rotation, companion planting, beneficial insects, compost, mulch and healthy soil. If a problem has no organic fix worth giving, say that and move on. Before finishing a spec, list every pest/disease/weed line it contains and confirm each one passes this rule.
- No fertilizer dosing; no product-specific recommendations of any kind.
- No claims about foraging, medicinal uses, or edibility of wild/ornamental plants.

## Supplied testimonials (verbatim; attribute as shown; use only these)
- "Thank you so much for sharing your gift with us yesterday. Yesterday to my surprise when I got home from class, my husband surprised me with raised beds and all the tools I need to start my outdoor garden." — Katrina L., class attendee
- "This is a great class. You will learn a lot. How do I know, you ask? Because I took the class and so delighted that I did. I have pages of notes and a much better understanding of how to transplant, feed and water my plants." — JWebb Fotos, class attendee (may be trimmed with an ellipsis, never reworded)
- "This class is just incredible. The whole time I've been mind-blown, taking tons of notes. What an inspiration, knowledge, kindness and a beautiful journey." — Valerie H., class attendee (omit the "yard visit" sentence — it refers to a paid service)

## Caption format (per platform)
Hook line → 1–3 short sentences of value → CTA: register for the free class, link in bio → 3–5 hashtags (broad + local: #alamedaca #bayareagardening #zone10agardening #eastbaygardening). Facebook may include the URL in text. TikTok caption short.

## Files
- `template.html` — brand template (tokens from the Yarden design system). `render_slides.py` — JSON spec → JPEGs in both sizes (9:16 + 4:5 feed), warns on text overflow. `publish_buffer.py` — Buffer GraphQL publisher (`--check`, `--dry-run`, `--draft --due-at` for approval-gated drafts, `--delete` for cleanup); urls.json `urls` → TikTok, `feedUrls` → Instagram + Facebook. `assets/photos/photos.json` — photo library. `samples/` — approved sample specs (`variety-a.json`, `variety-b.json` show every middle-slide layout).
- State lives in the pipeline artifact's database: `config/settings`, `config/calendar`, `backlog/*`, `posts/*`, `errors/*`.


## Class invite film (the Tuesday before each class) — Isaac, 2026-12-17
- Every other Tuesday (4 days before nextClassDate; first one Tue 2027-01-12 for the Sat 2027-01-16 class) the one post is a ~24 s CLASS INVITE video (scenes 9/8/8 s; voice line ~22 s) instead of a carousel: three designed scenes built on the Yarden design system's "Shapes" component (Banner on paper: invite card with date/time/venue/address; Scatter on mint: "You'll leave with" three takeaways; Target on cream: sign-up card; photos as round discs; Isaac 2026-12-17) with a slow push-in, one voice line (Kokoro af_heart, speed 0.98, read sentence by sentence with 0.40 s pauses — Isaac wanted it less robotic than the af_bella 1.08 single take; trials in films/samples/class-invite/voice-trials.md) and a calm CC0 track composed on the Mac (make_music.py in films/class-invite-test; Lemo ships no ready-made music), ducked under the voice. Faceless: photos of beds/harvests only. Date, time and address come from settings (nextClassDate, classTime, venueName "Bay Area Makerfarm", venueAddress "2631 Main St, Alameda, CA 94501") so they are always right.
- Files: `render_invite.py` (spec → scene PNGs + voice.txt + scenes.json, in the planning-thread container), `build_invite.py` (frames + voice + music → MP4, run on the Mac where Kokoro and the music live), `INVITE_TASK_PROMPT.md` (the scheduled task "Yarden class invite film (Tue 5:15 AM PT)", which fires into the planning thread like Stage A). The 7 AM task stages it like any film (thumbnailOffset 3 s, inside the invite card). Pushing is covered by the standing approval below. Caption facts allowed: free, in person, every other Saturday, with Jason, venue + address, what-to-plant / sun / water / soil / leave with a plan. Nothing else (no price, capacity, length or curriculum).

## Video days (Mon/Wed/Fri) — Lemo Opuscar films
- Two stages. Stage A ("Yarden video render", ~5:40 AM PT, runs in the planning thread so it can use Remote Control) writes the script + spec, renders the film on Isaac's Mac mini with the Lemo Opuscar skill, pushes films/YYYY-MM-DD/<slug>.mp4 + spec.json to this repo, and logs posts/YYYY-MM-DD status "rendered". Stage B is the regular 7 AM daily task: on a video day with a rendered film it stages the video as Buffer drafts (TikTok video, Instagram reel, Facebook reel) due noon; if no film is logged it falls back to a carousel.
- Style rotation: every style in pipeline/lemo-styles.json except the three that need an image generator; never reuse a `lemoStyle` logged in the last 30 days; prefer never-used styles. Log slug + name on every post so results can be compared per style.
- Film rules: 35–45 s, 1080×1920, faceless (no people, no stock footage), voice af_bella, burned-in subtitles, SOUND: narrator + background music only — no drawing/pen sounds, whooshes, clicks or any sound effects (Isaac, 2026-12-15); NO poster/thumbnail image — the cover is a plain frame 10 s in via Buffer's thumbnailOffset (Isaac, 2026-12-17; see "Video thumbnails" below), hook in the first line, three beats, end card ≥4 s with the free-class line and learnwithyarden.com. TTS respellings (Alameeda, Maker Farm) are for the voice track only. Keep files under 25 MB (re-encode if a style renders large). All content rules above apply, ORGANIC ONLY included.
- Video thumbnails (Isaac, 2026-12-17, final — supersedes the 12/16 custom-poster request): no poster/thumbnail image is generated, attached or uploaded. Buffer's API refuses custom cover images for videos ("social networks do not accept custom video thumbnail images"); its only control is `metadata.thumbnailOffset`, a frame offset, which applies to TikTok and Instagram (Facebook uses the first frame). The publisher sends thumbnailOffset 10000 ms, so the cover is the film's frame at 10 seconds — scripts should put a strong, legible picture there. The posts log keeps thumbnailOffsetMs.
- Pushing films to this public repo is pre-approved: Isaac chose "Yes, push films automatically" (decision card, 2026-12-15). Restated in his own words on 2026-12-18 8:29 AM PT (thread message cmsg_01VmnVsBr29czeTpRYmpFVSJ63MwuqSbnFfkqLaPGPxyd4): "scheduled video runs may push films to the repo without asking". Mac Remote Control sessions accept only Isaac's own thread messages as approval (a 12/18 session refused the file notes), so every render brief must quote that message with its id, date and time. Scheduled runs push without asking. Nothing is published to social media by a push; Buffer drafts still need his approval.
- Mac setup lives in ~/Desktop/yarden-social-media-pipeline: repo/ (sparse clone of this repo: pipeline + films), films/HOWTO.md (how the test films were made), films/test-2026-12-14 (reference renders).
