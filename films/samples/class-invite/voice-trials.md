# Class invite voice trials (2026-12-17)

Line: `films/samples/class-invite/scenes/voice.txt` (4 sentences). Engine: Kokoro v1.0 offline (`~/lemo-opuscar/core/tts/tts.py`),
Apache-2.0 voices, no credit line needed. tts.py supports only voice, speed and lang (no pause, pitch or expressiveness option),
so pauses are made by rendering each sentence separately and joining them with silence in ffmpeg (`films/class-invite-test/voice_trials.py`).
Measured, not guessed: wpm_speaking = words per minute over voiced frames only; pitch_sd/range = F0 spread in semitones
(a monotone read scores low); silence_frac = share of quiet frames.

| trial | voice | speed | pause (s) | duration (s) | wpm overall | wpm speaking | median F0 (Hz) | pitch SD (st) | pitch range 5–95% (st) | silence | note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| t01_bella_1.08_whole | af_bella | 1.08 | none (whole line) | 20.66 | 177 | 234 | 203 | 3.13 | 8.6 | 0.24 | old setting (baseline) |
| t02_bella_0.98_whole | af_bella | 0.98 | none (whole line) | 21.77 | 168 | 220 | 205 | 3.5 | 8.8 | 0.24 |  |
| t03_bella_0.98_p0.40 | af_bella | 0.98 | 0.4 | 22.67 | 161 | 219 | 202 | 3.11 | 8.4 | 0.26 |  |
| t04_heart_0.98_p0.40 | af_heart | 0.98 | 0.4 | 22.01 | 166 | 210 | 199 | 3.45 | 9.0 | 0.21 | **chosen** |
| t05_heart_0.95_p0.45 | af_heart | 0.95 | 0.45 | 22.45 | 163 | 208 | 198 | 3.46 | 9.2 | 0.22 |  |
| t06_heart_1.00_p0.35 | af_heart | 1.0 | 0.35 | 21.57 | 170 | 214 | 198 | 3.5 | 9.2 | 0.21 |  |
| t07_nicole_0.98_p0.40 | af_nicole | 0.98 | 0.4 | 34.25 | 107 | 200 | 153 | 3.6 | 6.7 | 0.47 | breathy/whispered: 47% silence, 34 s; out |
| t08_sarah_0.98_p0.40 | af_sarah | 0.98 | 0.4 | 22.07 | 166 | 219 | 194 | 3.91 | 12.7 | 0.24 |  |
| t09_michael_0.98_p0.40 | am_michael | 0.98 | 0.4 | 24.66 | 148 | 196 | 117 | 3.87 | 11.0 | 0.24 | male, 24.7 s |
| t10_george_0.98_p0.40 | bm_george | 0.98 | 0.4 | 24.49 | 149 | 190 | 141 | 3.45 | 12.3 | 0.21 | British male, 24.5 s |
| t11_bella_0.98_p0.50 | af_bella | 0.98 | 0.5 | 22.97 | 159 | 219 | 202 | 3.11 | 8.4 | 0.27 |  |

Whisper (base.en) transcribed t03, t04, t05, t08 and t10 word-for-word correctly (only number/punctuation formatting differs; "yarden" heard as "Yardin" in all, as before).

**Chosen: af_heart, speed 0.98, sentences joined with 0.40 s silence (t04, 22.0 s).** Against the old af_bella 1.08 single-pass read it speaks
10% slower (210 vs 234 wpm while speaking), has more pitch movement (SD 3.45 vs 3.13 st, range 9.0 vs 8.6 st) and real breaths between sentences.
af_heart is Kokoro's highest-graded voice and speaks a little slower than af_bella at the same speed (210 vs 219 wpm); af_bella split
into sentences measured flatter (SD 3.11) than af_heart split (3.45). The pitch numbers are close, so the pauses and pace do most of the work. t05 (0.95, 0.45 s) is nearly identical
and a fine alternate if it should be slower still. af_sarah measured the widest pitch range but is a lower-quality Kokoro voice; the male voices
run 24.5 s+ and change the brand's narrator; af_nicole is a whisper voice.
I could only measure, not listen: worth a listen to t04 vs t05 vs t08 in `films/class-invite-test/voice-trials/`.
