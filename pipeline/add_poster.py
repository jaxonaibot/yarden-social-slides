#!/usr/bin/env python3
"""Splice the custom poster card in as the first POSTER_SECONDS of a Yarden film.
Usage:  python3 add_poster.py film.mp4 poster.jpg out.mp4
Why: Buffer/TikTok/Instagram/Facebook do not accept a separate cover image for videos
(Buffer: "social networks do not accept custom video thumbnail images"); the only control is
a frame offset. So the designed card becomes the opening frames and the publisher sets
thumbnailOffsetMs = POSTER_THUMB_MS, which lands inside the card on every platform.
Output: 1080x1920, H.264 yuv420p, 24 fps, AAC 48 kHz stereo, faststart; the card is silent.
Prints the output path; exits non-zero on any ffmpeg error.
"""
import subprocess, sys, json, pathlib

POSTER_SECONDS = 0.5      # the card holds this long before the film starts
POSTER_THUMB_MS = 250     # thumbnailOffset the publisher sends (middle of the card)

def probe(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                                   "stream=sample_rate,channels", "-of", "json", path])
    s = (json.loads(out).get("streams") or [{}])[0]
    return int(s.get("sample_rate", 48000)), int(s.get("channels", 2))

def add_poster(film, poster, out):
    sr, ch = probe(film)
    layout = "stereo" if ch == 2 else "mono"
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-loop", "1", "-framerate", "24", "-t", str(POSTER_SECONDS), "-i", poster,
           "-f", "lavfi", "-t", str(POSTER_SECONDS), "-i", f"anullsrc=r={sr}:cl={layout}",
           "-i", film,
           "-filter_complex",
           f"[0:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,"
           f"format=yuv420p,fps=24,setsar=1[pv];"
           f"[2:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,"
           f"format=yuv420p,fps=24,setsar=1[fv];"
           f"[1:a]aformat=sample_rates={sr}:channel_layouts={layout}[pa];"
           f"[2:a]aformat=sample_rates={sr}:channel_layouts={layout}[fa];"
           f"[pv][pa][fv][fa]concat=n=2:v=1:a=1[v][a]",
           "-map", "[v]", "-map", "[a]",
           "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out]
    subprocess.check_call(cmd)
    return out

if __name__ == "__main__":
    film, poster, out = sys.argv[1:4]
    print(add_poster(film, poster, out))
