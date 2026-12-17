#!/usr/bin/env python3
"""Put the custom poster card into a Yarden film at the cover point (POSTER_AT seconds).
Usage:  python3 add_poster.py film.mp4 poster.jpg out.mp4 [--at SECONDS]
Why: Buffer/TikTok/Instagram/Facebook do not accept a separate cover image for videos
(Buffer: "social networks do not accept custom video thumbnail images"); the only control is
a frame offset. So the designed card is overlaid on the picture for POSTER_HOLD seconds
centred on POSTER_AT (narration and music keep playing underneath, nothing is cut or paused),
and the publisher sends thumbnailOffsetMs = POSTER_THUMB_MS, which lands on the card.
Isaac, 2026-12-17: the cover offset is 10 seconds into the video (was 0.25 s at the start).
Output: 1080x1920, H.264 yuv420p, 24 fps, AAC, faststart; same length as the input.
Prints the output path; exits non-zero on any ffmpeg error.
"""
import subprocess, sys, json, pathlib, argparse

POSTER_AT = 10.0          # seconds into the film where the cover frame is taken
POSTER_HOLD = 0.5         # the card is visible this long, centred on POSTER_AT
POSTER_THUMB_MS = int(POSTER_AT * 1000)   # thumbnailOffset the publisher sends

def duration(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", path])
    return float(json.loads(out)["format"]["duration"])

def add_poster(film, poster, out, at=POSTER_AT, hold=POSTER_HOLD):
    d = duration(film)
    if d < at + hold:
        raise SystemExit(f"film is only {d:.1f} s; the cover point {at} s is past its end")
    t0, t1 = at - hold / 2, at + hold / 2
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-i", film,
           "-loop", "1", "-framerate", "24", "-t", str(hold), "-i", poster,
           "-filter_complex",
           f"[0:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,fps=24,setsar=1[fv];"
           f"[1:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1,setpts=PTS+{t0}/TB[pv];"
           f"[fv][pv]overlay=eof_action=pass:enable='between(t,{t0},{t1})',format=yuv420p[v]",
           "-map", "[v]", "-map", "0:a",
           "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out]
    subprocess.check_call(cmd)
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("film"); ap.add_argument("poster"); ap.add_argument("out")
    ap.add_argument("--at", type=float, default=POSTER_AT)
    a = ap.parse_args()
    print(add_poster(a.film, a.poster, a.out, a.at))
