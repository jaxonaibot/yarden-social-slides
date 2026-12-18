#!/usr/bin/env python3
"""Publish a rendered Yarden slideshow to TikTok, Facebook and Instagram through Buffer's GraphQL API.

Usage:
  python3 publish_buffer.py spec.json urls.json [--dry-run] [--mode shareNow|addToQueue|customScheduled] [--due-at ISO8601]
                            [--draft] [--only tiktok,instagram]
  python3 publish_buffer.py --check            # verify token + list channels, no posting

  --draft          create the posts as Buffer DRAFTS (saveToDraft). Nothing publishes until Isaac approves each one
                   in Buffer. Combine with --mode customScheduled --due-at <ISO8601 UTC> so an approved draft keeps
                   that time; an unapproved draft never goes out.
  --due-at         ISO 8601 UTC time, e.g. 2026-12-15T20:00:00.000Z. Implies --mode customScheduled.

spec.json  : the slideshow spec (needs "captions": {instagram, facebook, tiktok} — "caption" also accepted and slides[0].text as the hook)
urls.json  : {"urls": [...9:16 JPEG URLs...], "feedUrls": [...4:5 JPEG URLs...]} — public image URLs in slide order.
             "urls" (1080x1920) go to TikTok. "feedUrls" (1080x1350, from out/feed/) go to Instagram + Facebook,
             whose feeds cap portrait images at 4:5 and pillarbox anything taller (white bars on both sides).
             If "feedUrls" is missing, it looks for <dir>/feed/<file> next to each URL; if those are not all live,
             Instagram/Facebook fall back to "urls" and the result carries a warning.

VIDEO POSTS (Mon/Wed/Fri Lemo films): urls.json is {"videoUrl": "<public .mp4 URL>"} ("thumbnailOffsetMs": 10000 — Isaac 2026-12-17: no poster image, the cover is the film's frame 10 s in) and the spec
             has "format": "video", "hook" (on-screen/title line) and "captions". The script uploads the file to Buffer once
             (POST uploads.buffer.com/uploads/url, polls until the asset is ready) and attaches the same asset to all three
             channels: Instagram as a reel (shared to feed), Facebook as a reel (falls back to a plain video post if Buffer
             refuses the reel), TikTok as a video (title = hook). Same --draft / --due-at rules as carousels.

STORIES (Isaac, 2026-12-18 "add Stories"; same day: Instagram only, no Facebook Story): on video posts, --stories also
             creates an Instagram Story from the same uploaded film (one video 3-60 s; Buffer publishes it automatically
             for a Professional IG account; no text, links or music on an automatic Story). --stories-only skips the three feed
             posts and makes just the Stories (used to add Stories to a film already drafted). --story-link <url> makes
             the Instagram Story a "Notify Me" reminder post instead (schedulingType notification, link + text noted in
             stickerFields): Buffer pings Isaac's phone at the due time and he finishes it in the Instagram app with the
             link sticker. Used on class-invite Tuesdays only. Stories never go to TikTok and never from carousels.
             Story result is keyed instagram_story; a Story failure is reported in "storyErrors" but
             does not fail the run (exit 0) when the feed posts succeeded.

Env: BUFFER_ACCESS_TOKEN (required unless --dry-run).
Exit code 0 = every channel accepted; 2 = at least one channel failed (details in stdout JSON). Never retries.
"""
import json, os, sys, re, time, urllib.request, urllib.error

API = "https://api.buffer.com"
SERVICES = ("tiktok", "facebook", "instagram")
FEED_SERVICES = ("instagram", "facebook")   # get the 4:5 feedUrls

def gql(token, query, variables=None):
    body = json.dumps({"query": query, "variables": variables or {}}).encode()
    req = urllib.request.Request(API, data=body, headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {token}", "User-Agent": "yarden-social-pipeline/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read()[:500].decode(errors='replace')}")
    if data.get("errors"):
        raise RuntimeError("GraphQL errors: " + json.dumps(data["errors"])[:800])
    return data["data"]

def channels(token):
    orgs = gql(token, "query { account { organizations { id name } } }")["account"]["organizations"]
    out = []
    for o in orgs:
        for c in gql(token, 'query($o: OrganizationId!) { channels(input: { organizationId: $o }) { id name service } }', {"o": o["id"]})["channels"]:
            out.append({**c, "organization": o["name"]})
    return out

UPLOADS = "https://uploads.buffer.com/uploads/url"
ASSETS_Q = """
query Assets($input: AssetsInput!) {
  assets(input: $input) { edges { node { id status type } } }
}"""

def org_id(token):
    orgs = gql(token, "query { account { organizations { id name } } }")["account"]["organizations"]
    if not orgs:
        raise RuntimeError("no Buffer organization on this token")
    return orgs[0]["id"]

def upload_video(token, url, name, org):
    """Ask Buffer to pull a public video URL into its asset store. Returns the asset id once status is 'ready'."""
    body = json.dumps({"url": url, "metadata": {"name": name, "organizationId": org}}).encode()
    req = urllib.request.Request(UPLOADS, data=body, headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {token}", "Prefer": "wait=60",
        "User-Agent": "yarden-social-pipeline/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            data = json.loads(r.read()); code = r.status
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"upload HTTP {e.code}: {e.read()[:500].decode(errors='replace')}")
    asset_id = data.get("id")
    if not asset_id:
        raise RuntimeError("upload returned no asset id: " + json.dumps(data)[:300])
    status = data.get("status")
    wait = 5
    while status != "ready":
        if status == "failed":
            raise RuntimeError("Buffer could not fetch the video (asset failed)")
        time.sleep(wait); wait = min(wait * 2, 60)
        nodes = gql(token, ASSETS_Q, {"input": {"organizationId": org, "ids": [asset_id]}})["assets"]["edges"]
        status = (nodes[0]["node"]["status"] if nodes else "processing")
        if wait >= 60 and status != "ready":
            raise RuntimeError(f"video asset still '{status}' after polling; giving up")
    return asset_id

def pick_channels(all_channels):
    picked = {}
    for s in SERVICES:
        matches = [c for c in all_channels if str(c.get("service", "")).lower() == s]
        if len(matches) == 1:
            picked[s] = matches[0]
        elif len(matches) > 1:
            wanted = os.environ.get(f"BUFFER_{s.upper()}_CHANNEL_ID")
            m = [c for c in matches if c["id"] == wanted]
            picked[s] = m[0] if m else None
        else:
            picked[s] = None
    return picked

CREATE = """
mutation Create($input: CreatePostInput!) {
  createPost(input: $input) {
    ... on PostActionSuccess { post { id dueAt status } }
    ... on MutationError { message }
  }
}"""

def derive_feed_urls(urls):
    """When urls.json has no feedUrls, look for the 4:5 copies hosted next to the 9:16 ones in a feed/ subfolder.
    Returns the list only if every one answers HTTP 200 with an image type; otherwise None."""
    out = []
    for u in urls:
        base, _, name = u.rpartition("/")
        f = f"{base}/feed/{name}"
        try:
            req = urllib.request.Request(f, method="HEAD", headers={"User-Agent": "yarden-social-pipeline/1.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                if r.status != 200 or not r.headers.get("Content-Type", "").startswith("image/"):
                    return None
        except Exception:
            return None
        out.append(f)
    return out

DELETE = """
mutation Delete($input: DeletePostInput!) {
  deletePost(input: $input) {
    ... on DeletePostSuccess { id }
    ... on MutationError { message }
  }
}"""

def build_input(service, channel_id, spec, urls, mode, due_at=None, draft=False, fb_type="post"):
    cap = spec.get("captions") or spec.get("caption") or {}
    if not cap:
        raise RuntimeError('spec needs "captions": {instagram, facebook, tiktok}')
    text = cap.get(service) or cap.get("instagram")
    if spec.get("format") == "todo":
        hook = spec.get("heading") or f"Weekly garden to-do list, {spec.get('week', '')}".strip(", ")
    else:
        hook = re.sub(r"<[^>]+>", "", spec["slides"][0]["text"])
    if service == "tiktok" and any(u.lower().endswith(".png") for u in urls):
        raise RuntimeError("TikTok photo posts reject PNG — slides must be JPEG")
    assets = [{"image": {"url": u, "metadata": {"altText": ("Yarden weekly garden to-do list" if spec.get("format") == "todo" else f"Slide {i+1} of a Yarden gardening tip")}}} for i, u in enumerate(urls)]
    return finish_input(service, channel_id, text, hook, assets, mode, due_at, draft, video=False, fb_type=fb_type)

def build_video_input(service, channel_id, spec, asset_id, thumb_ms, mode, due_at=None, draft=False, fb_type="reel"):
    cap = spec.get("captions") or spec.get("caption") or {}
    text = cap.get(service) or cap.get("instagram")
    hook = re.sub(r"<[^>]+>", "", spec.get("hook") or spec.get("title") or "Yarden")
    assets = [{"video": {"id": asset_id, **({"metadata": {"thumbnailOffset": int(thumb_ms)}} if thumb_ms is not None else {})}}]
    return finish_input(service, channel_id, text, hook, assets, mode, due_at, draft, video=True, fb_type=fb_type)

def finish_input(service, channel_id, text, hook, assets, mode, due_at, draft, video, fb_type="post"):
    inp = {"text": text, "channelId": channel_id, "schedulingType": "automatic", "mode": mode, "assets": assets}
    if due_at:
        inp["dueAt"] = due_at
    if draft:
        inp["saveToDraft"] = True
    if service == "instagram":
        inp["metadata"] = {"instagram": {"type": ("reel" if video else "post"), "shouldShareToFeed": True}}
    elif service == "facebook":
        inp["metadata"] = {"facebook": {"type": (fb_type if video else "post")}}
    elif service == "tiktok":
        inp["metadata"] = {"tiktok": {"title": hook[:90]}}
    return inp

STORY_SERVICES = ("instagram",)   # Stories: Instagram ONLY. Isaac 2026-12-18 2:15 PM PT: "doesn't do a Facebook story, only Instagram" (no FB/TikTok Stories, none from carousels)

def build_story_input(service, channel_id, spec, asset_id, mode, due_at=None, draft=False, story_link=None):
    """One Story from the already-uploaded film. Automatic Stories carry no text (Buffer refuses captions/links/music on
    an automatic Story). With story_link (Instagram only) the Story becomes a notification ("Notify Me") post whose
    reminder tells Isaac what link sticker and text to add in the Instagram app."""
    assets = [{"video": {"id": asset_id}}]
    inp = {"text": "", "channelId": channel_id, "schedulingType": "automatic", "mode": mode, "assets": assets}
    if due_at:
        inp["dueAt"] = due_at
    if draft:
        inp["saveToDraft"] = True
    if service == "instagram":
        meta = {"type": "story", "shouldShareToFeed": False}
        if story_link:
            hook = re.sub(r"<[^>]+>", "", spec.get("hook") or spec.get("title") or "Free gardening class")
            inp["schedulingType"] = "notification"
            inp["text"] = f"{hook} — add the link sticker: {story_link}"
            meta["stickerFields"] = {"other": f"Link sticker → {story_link} (tap to sign up)", "text": hook[:80]}
        inp["metadata"] = {"instagram": meta}
    elif service == "facebook":
        inp["metadata"] = {"facebook": {"type": "story"}}
    else:
        raise RuntimeError(f"no Stories for {service}")
    return inp

def create_stories(token, spec, asset_id, picked, mode, due_at, draft, story_link, results, dry=False):
    """Create the Instagram Story from asset_id (STORY_SERVICES). Fills results[<service>_story]; returns the list of failed story keys."""
    failed = []
    for s in STORY_SERVICES:
        key = f"{s}_story"
        if dry:
            results[key] = {"dryRun": True, "input": build_story_input(s, "<channel>", spec, "<asset-id>", mode, due_at, draft, story_link if s == "instagram" else None)}
            continue
        c = picked.get(s)
        if not c:
            results[key] = {"ok": False, "error": f"no unique {s} channel connected in Buffer"}; failed.append(key); continue
        try:
            res = gql(token, CREATE, {"input": build_story_input(s, c["id"], spec, asset_id, mode, due_at, draft, story_link if s == "instagram" else None)})["createPost"]
            if res.get("post"):
                results[key] = {"ok": True, "postId": res["post"]["id"], "dueAt": res["post"].get("dueAt"), "status": res["post"].get("status"), "channel": c["name"], "draft": draft, "assetId": asset_id, "type": "story",
                                **({"notifyMe": True, "storyLink": story_link} if (s == "instagram" and story_link) else {})}
            else:
                results[key] = {"ok": False, "error": res.get("message", "unknown MutationError"), "channel": c["name"]}; failed.append(key)
        except Exception as e:
            results[key] = {"ok": False, "error": str(e), "channel": c["name"]}; failed.append(key)
        time.sleep(1)
    return failed

def main(argv):
    dry = "--dry-run" in argv
    mode = "shareNow"
    if "--mode" in argv:
        mode = argv[argv.index("--mode") + 1]
    only = None
    if "--only" in argv:
        only = [x.strip().lower() for x in argv[argv.index("--only") + 1].split(",") if x.strip()]
    due_at = None
    if "--due-at" in argv:
        due_at = argv[argv.index("--due-at") + 1]
        if not re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$", due_at):
            print(json.dumps({"ok": False, "error": "--due-at must be ISO 8601 UTC like 2026-12-15T20:00:00.000Z"})); return 2
        mode = "customScheduled"
    draft = "--draft" in argv
    stories = "--stories" in argv or "--stories-only" in argv
    stories_only = "--stories-only" in argv
    story_link = argv[argv.index("--story-link") + 1] if "--story-link" in argv else None
    token = os.environ.get("BUFFER_ACCESS_TOKEN")
    if "--delete" in argv:   # python3 publish_buffer.py --delete <postId> [<postId> ...]   (cleanup of test drafts)
        if not token:
            print(json.dumps({"ok": False, "error": "BUFFER_ACCESS_TOKEN not set"})); return 2
        ids = argv[argv.index("--delete") + 1:]
        out = {}
        for pid in ids:
            try:
                out[pid] = gql(token, DELETE, {"input": {"id": pid}})["deletePost"]
            except Exception as e:
                out[pid] = {"error": str(e)}
        print(json.dumps({"ok": all("id" in (v or {}) for v in out.values()), "deleted": out}, indent=2)); return 0
    if "--check" in argv:
        if not token:
            print(json.dumps({"ok": False, "error": "BUFFER_ACCESS_TOKEN not set"})); return 2
        ch = channels(token)
        print(json.dumps({"ok": True, "channels": ch, "picked": {k: (v or {}).get("id") for k, v in pick_channels(ch).items()}}, indent=2)); return 0
    skip = {mode, due_at, story_link} | ({argv[argv.index("--only") + 1]} if only is not None else set())
    args = [a for a in argv if not a.startswith("--") and a not in skip]
    services = [s for s in SERVICES if only is None or s in only]
    spec = json.load(open(args[0])); url_doc = json.load(open(args[1]))
    if spec.get("format") == "video" or url_doc.get("videoUrl"):
        return main_video(spec, url_doc, services, mode, due_at, draft, dry, token, stories=stories, stories_only=stories_only, story_link=story_link)
    if stories:
        print(json.dumps({"ok": False, "error": "Stories are made from films only, never from carousels or the to-do image (Isaac 2026-12-18)"})); return 2
    urls = url_doc["urls"]; feed_urls = url_doc.get("feedUrls")
    if spec.get("format") == "todo":
        assert len(urls) == 1, "a weekly to-do post is exactly one image"
    else:
        assert 5 <= len(urls) <= 7, "need 5-7 slide URLs"
    if feed_urls is not None:
        assert len(feed_urls) == len(urls), "feedUrls must have one URL per slide, same order as urls"
    if feed_urls is None:
        feed_urls = derive_feed_urls(urls)   # .../slides/DATE/x.jpg -> .../slides/DATE/feed/x.jpg, if all are live
    urls_for = lambda s: (feed_urls or urls) if s in FEED_SERVICES else urls
    warning = None if feed_urls else "no 4:5 feed images found: Instagram/Facebook got 9:16 images and will show white side bars"
    results = {}
    if dry:
        for s in services:
            results[s] = {"dryRun": True, "input": build_input(s, "<channel>", spec, urls_for(s), mode, due_at, draft)}
        print(json.dumps({"ok": True, "dryRun": True, "warning": warning, "results": results}, indent=2)); return 0
    if not token:
        print(json.dumps({"ok": False, "error": "BUFFER_ACCESS_TOKEN not set"})); return 2
    picked = pick_channels(channels(token))
    ok = True
    for s in services:
        c = picked.get(s)
        if not c:
            results[s] = {"ok": False, "error": f"no unique {s} channel connected in Buffer (set BUFFER_{s.upper()}_CHANNEL_ID if several)"}; ok = False; continue
        try:
            res = gql(token, CREATE, {"input": build_input(s, c["id"], spec, urls_for(s), mode, due_at, draft)})["createPost"]
            if res.get("post"):
                results[s] = {"ok": True, "postId": res["post"]["id"], "dueAt": res["post"].get("dueAt"), "status": res["post"].get("status"), "channel": c["name"], "draft": draft}
            else:
                results[s] = {"ok": False, "error": res.get("message", "unknown MutationError"), "channel": c["name"]}; ok = False
        except Exception as e:
            results[s] = {"ok": False, "error": str(e), "channel": c["name"]}; ok = False
        time.sleep(1)
    print(json.dumps({"ok": ok, "warning": warning, "results": results}, indent=2))
    return 0 if ok else 2

def main_video(spec, url_doc, services, mode, due_at, draft, dry, token, stories=False, stories_only=False, story_link=None):
    video_url = url_doc["videoUrl"]; thumb = url_doc.get("thumbnailOffsetMs")   # 10000 = cover is the frame 10 s in (Isaac 2026-12-17, no poster image); None = platforms pick a frame
    assert video_url.lower().endswith(".mp4"), "videoUrl must be a direct public .mp4 link"
    results = {}
    if stories_only:
        services = []
    if dry:
        for s in services:
            results[s] = {"dryRun": True, "input": build_video_input(s, "<channel>", spec, "<asset-id>", thumb, mode, due_at, draft)}
        if stories:
            create_stories(None, spec, None, {}, mode, due_at, draft, story_link, results, dry=True)
        print(json.dumps({"ok": True, "dryRun": True, "videoUrl": video_url, "results": results}, indent=2)); return 0
    if not token:
        print(json.dumps({"ok": False, "error": "BUFFER_ACCESS_TOKEN not set"})); return 2
    org = org_id(token)
    try:
        asset_id = upload_video(token, video_url, video_url.rsplit("/", 1)[-1], org)
    except Exception as e:
        print(json.dumps({"ok": False, "stage": "upload", "error": str(e)})); return 2
    picked = pick_channels(channels(token))
    ok = True
    for s in services:
        c = picked.get(s)
        if not c:
            results[s] = {"ok": False, "error": f"no unique {s} channel connected in Buffer"}; ok = False; continue
        tries = ["reel", "post"] if s == "facebook" else [None]
        for fb_type in tries:
            try:
                res = gql(token, CREATE, {"input": build_video_input(s, c["id"], spec, asset_id, thumb, mode, due_at, draft, fb_type=fb_type or "reel")})["createPost"]
                if res.get("post"):
                    results[s] = {"ok": True, "postId": res["post"]["id"], "dueAt": res["post"].get("dueAt"), "status": res["post"].get("status"), "channel": c["name"], "draft": draft, "assetId": asset_id, **({"facebookType": fb_type} if fb_type else {})}
                    break
                msg = res.get("message", "unknown MutationError")
                results[s] = {"ok": False, "error": msg, "channel": c["name"]}
                if fb_type == "reel" and "reel" in msg.lower():
                    continue   # Facebook refused the reel: try once as a plain video post
                ok = False; break
            except Exception as e:
                results[s] = {"ok": False, "error": str(e), "channel": c["name"]}; ok = False; break
        else:
            ok = False
        time.sleep(1)
    story_errors = create_stories(token, spec, asset_id, picked, mode, due_at, draft, story_link, results) if stories else []
    out = {"ok": ok, "assetId": asset_id, "results": results}
    if stories:
        out["storiesOk"] = not story_errors
        if story_errors:
            out["storyErrors"] = story_errors
    if stories_only and story_errors:
        ok = False
    print(json.dumps(out, indent=2))
    return 0 if ok else 2

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
