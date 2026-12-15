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

def build_input(service, channel_id, spec, urls, mode, due_at=None, draft=False):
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
    inp = {"text": text, "channelId": channel_id, "schedulingType": "automatic", "mode": mode, "assets": assets}
    if due_at:
        inp["dueAt"] = due_at
    if draft:
        inp["saveToDraft"] = True
    if service == "instagram":
        inp["metadata"] = {"instagram": {"type": "post", "shouldShareToFeed": True}}
    elif service == "facebook":
        inp["metadata"] = {"facebook": {"type": "post"}}
    elif service == "tiktok":
        inp["metadata"] = {"tiktok": {"title": hook[:90]}}
    return inp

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
    skip = {mode, due_at} | ({argv[argv.index("--only") + 1]} if only is not None else set())
    args = [a for a in argv if not a.startswith("--") and a not in skip]
    services = [s for s in SERVICES if only is None or s in only]
    spec = json.load(open(args[0])); url_doc = json.load(open(args[1]))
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

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
