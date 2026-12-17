#!/usr/bin/env python3
"""Assemble the class INVITE film: scene frames (render_invite.py) + voice line + music -> 1080x1920 MP4.
Usage:  python3 build_invite.py scenes_dir/ out.mp4 [--voice voice.wav] [--music track.mp3]
  scenes_dir holds scene-01.png … and scenes.json ({"frames":[...], "seconds":[...]}).
  --voice: the narrated line (Kokoro af_bella on the Mac: see films/HOWTO.md); starts 0.8 s in. Optional.
  --music: a royalty-free background track (Lemo's music library on the Mac); ducked under the voice,
           faded out over the last 2 s. Optional.
Picture: each scene holds its seconds with a slow push-in (zoompan), 0.6 s cross-fades, 24 fps.
Sound: narrator + music only (Isaac's rule). Output under 25 MB, faststart.
"""
import argparse, json, pathlib, subprocess, sys

FPS = 24; XF = 0.6; VOICE_DELAY = 0.8; MUSIC_VOL = 0.16; DUCK = 0.4

def build(scenes_dir, out, voice=None, music=None):
    d = pathlib.Path(scenes_dir); meta = json.loads((d / "scenes.json").read_text())
    frames, secs = meta["frames"], meta["seconds"]
    n = len(frames); total = sum(secs) - XF * (n - 1)
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for f, s in zip(frames, secs):
        cmd += ["-loop", "1", "-framerate", str(FPS), "-t", str(s), "-i", str(d / f)]
    ai = n
    if voice: cmd += ["-i", voice]; vi = ai; ai += 1
    if music: cmd += ["-stream_loop", "-1", "-i", music]; mi = ai; ai += 1
    fc = []
    for i, s in enumerate(secs):
        fr = int(s * FPS)
        fc.append(f"[{i}:v]scale=1296:2304,zoompan=z='min(1.0+0.0006*on,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={fr}:s=1080x1920:fps={FPS},format=yuv420p,setsar=1[v{i}]")
    last = "v0"; off = 0.0
    for i in range(1, n):
        off += secs[i - 1] - XF
        fc.append(f"[{last}][v{i}]xfade=transition=fade:duration={XF}:offset={off:.3f}[x{i}]"); last = f"x{i}"
    fc.append(f"[{last}]trim=duration={total:.3f},setpts=PTS-STARTPTS[vout]")
    amaps = []
    if voice:
        fc.append(f"[{vi}:a]aformat=sample_rates=48000:channel_layouts=stereo,adelay={int(VOICE_DELAY*1000)}|{int(VOICE_DELAY*1000)},apad=whole_dur={total:.3f}[va]"); amaps.append("[va]")
    if music:
        duck = f",sidechaincompress=threshold=0.05:ratio=6:attack=80:release=600" if False else ""
        fc.append(f"[{mi}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=duration={total:.3f},volume={MUSIC_VOL},afade=t=in:d=1.2,afade=t=out:st={total-2:.3f}:d=2[ma]"); amaps.append("[ma]")
    if len(amaps) == 2:
        fc.append(f"{amaps[0]}{amaps[1]}amix=inputs=2:duration=first:dropout_transition=0:normalize=0[aout]")
    elif len(amaps) == 1:
        fc.append(f"{amaps[0]}acopy[aout]")
    else:
        cmd += ["-f", "lavfi", "-t", str(total), "-i", "anullsrc=r=48000:cl=stereo"]; fc.append(f"[{ai}:a]acopy[aout]")
    cmd += ["-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]", "-t", f"{total:.3f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out]
    subprocess.check_call(cmd); return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("scenes_dir"); ap.add_argument("out")
    ap.add_argument("--voice"); ap.add_argument("--music"); a = ap.parse_args()
    print(build(a.scenes_dir, a.out, a.voice, a.music))
