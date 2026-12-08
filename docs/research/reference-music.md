# The music in the PS2-cutscene references, what ours got wrong, and the new beds

The user said the music in our PS2-cutscene shorts "doesn't sound like the videos I sent". This page records what the
reference music actually is, measured, and what replaced our numpy bed.

The references were analysed privately and offline. No reference audio, stem, melody or recording is in the repo, the
music library or any output. The beds are original. The reference stems were used for two things only: the long-term
measurements below, and the originality gate, which compares every candidate bed against them and rejects any bed that
follows them.

## Method

- **Separation.** Demucs `htdemucs` (MIT code; weights from the official Demucs release) split each clip into voice and
  music, plus a 4-stem pass for drums and bass. It ran locally, through `memguard`, one clip at a time. Peak RSS was
  about 1.0 GB per clip.
- **Measures on the music stem** (librosa 0.11 and numpy/scipy):
  - BS.1770 loudness, and band shares from the Welch spectrum.
  - Energy per octave on a CQT.
  - Tempo from onset-envelope autocorrelation and beat tracking, and pulse period from the "other" stem.
  - Key and chord templates on 1 s chroma, and harmonic change rate.
  - pYIN bass-note sequence and the loop period (chroma self-similarity).
  - HPSS ratio, decay 250 ms after onsets, envelope depth, stereo correlation, and tuning offset.
  - Mel and CQT spectrograms, inspected as images.
- **No listening.** Nothing here was judged by ear. Every statement is a measurement or a reading of a spectrogram.

## The reference music in words

| clip | what it is |
|---|---|
| **Kosher Capital** ("Mountain house", 19.6 s) | A **slowed + reverb, dreamy, melancholic electronic loop**. A pulsing **eighth-note synth-pluck / keys chord texture**, washed in long reverb, sits over a **loud sustained sub bass** that follows the chord roots (F#1–C#2, 46–69 Hz). One chord per bar in a **four-chord minor-key loop** (i–v–III–VII shape, maj7/add9 colours), each loop about 8.6 s. Tempo is about 111 bpm (eighths 0.27 s apart). The tuning is about half a semitone off concert pitch, the mark of a sped-down/slowed edit. There are **no drums**: the drum stem is −41 LU under the music. A brick-wall low-pass sits at about 5 kHz. The image is near mono. The texture is steady from the first frame to a hard cut at the end, with no intro and no outro. |
| Swiss (19.0 s) | **The same piece**: same bass-root sequence, loop 8.8 s, tuning +0.15 st, a slightly different speed. It starts sparse, then a **filtered white-noise riser** (2.3–5 s) leads into the full pulse at 5 s. No drums. |
| Golf (30.3 s) | **The same progression a semitone higher** (G–D–Bb–F roots), loop 8.2 s. It has a break with a noise sweep (5.5–8 s) and a few **sparse drum hits/fills** at section changes (drum stem −6 LU there). Otherwise it is the same pulse and sub texture. |
| Luca Maxim (27.2 s) | **The same recording as Kosher Capital** (identical bass sequence, loop 8.64 s, tuning offset). Here it is mixed lower under a louder voice. |
| Earlier reel (`ssstik…mov`, 25.2 s) | **The same recording again** (loop 8.64 s). The music sits slightly over the voice. |

All five references therefore use one trending sound, at different speeds and transpositions.

### Per-clip measurements (music stem)

| measure | Kosher | Swiss | Golf | Maxim | reel | ours before: wharton / maxim-demo-1 |
|---|---|---|---|---|---|---|
| tempo (onset autocorrelation) | 73.8 / 147.7 (eighths 0.27 s → ~111 bpm) | 110 / 143.6 | 78.3 / 156.6 | 73.8 / 110 | 73.8 / 110 | 161 / 66 (no pulse) |
| loop period | 8.64 s | 8.80 s | 8.20 s | 8.64 s | 8.64 s | 1.5 s (no loop structure) |
| tuning offset | −0.49 st | +0.15 st | +0.37 st | +0.49 st | +0.47 st | 0.00 |
| key (template) | F# minor | F# minor | G minor | D minor/F# minor (detuned) | F# minor | E minor |
| harmonic changes per 10 s | 9.2 | 10.0 | 9.6 | 9.9 | 9.9 | 3.5 / 3.7 |
| drums vs music (LU) | −40.6 | −41.5 | −6.2 (hits only) | −42.6 | −17.4 | −23.9 / −38.2 |
| bass vs music (LU) | −2.0 | −1.2 | −2.2 | −1.9 | −1.8 | −5.9 / −2.4 |
| 20–60 / 60–120 / 120–250 Hz share (dB) | −2.7 / −6.9 / −9.6 | −2.1 / −9.1 / −9.9 | −3.1 / −6.9 / −9.4 | −2.6 / −7.3 / −10.6 | −2.8 / −7.0 / −10.2 | **−12.5** / −5.4 / −10.8 and −9.0 / **−2.6** / −9.8 |
| 250–500 / 500–1k / 1–2k (dB) | −11.3 / −13.4 / −18.8 | −10.7 / −13.7 / −19.7 | −10.8 / −12.1 / −16.8 | −10.8 / −13.8 / −17.6 | −10.5 / −13.2 / −18.0 | **−4.2** / −9.1 / −13.5 and −9.4 / −12.8 / −13.6 |
| 2–4k / 4–8k / 8–16k (dB) | −19.6 / −28.7 / −59.6 | −21.9 / −29.6 / −57.0 | −17.7 / −23.3 / −38.1 | −16.9 / −24.7 / −59.1 | −17.1 / −25.1 / −49.2 | −16.9 / −23.4 / −51.8 and −21.0 / −30.0 / −58.8 |
| octave energy C1 / C2 / C3 (dB) | −1.1 / −7.1 / −16.8 | −0.6 / −9.9 / −18.1 | −1.0 / −7.6 / −17.1 | −1.0 / −7.6 / −17.9 | −1.1 / −7.1 / −17.8 | **−7.6 / −2.1** / −14.3 and −6.1 / −1.6 / −14.4 |
| 99 % / 99.9 % roll-off (Hz) | 2288 / 4253 | 1491 / 4097 | 3505 / 5464 | 3472 / 4904 | 3413 / 4910 | 3117 / 5383 and 1965 / 3994 |
| stereo correlation / side vs mid | 0.81 / −10.0 dB | 0.93 / −14.9 | 0.80 / −9.9 | 0.92 / −14.0 | 0.92 / −14.3 | **0.64 / −6.4** and 0.77 / −8.9 |
| onsets per s | 5.45 | 4.42 | 4.62 | 4.70 | 4.92 | 3.50 / 1.65 |
| decay 250 ms after onsets | 0.4 dB | 1.1 | 0.5 | 0.2 | 0.5 | 0.2 / 0.1 |
| envelope depth p90–p10 | 9.4 dB | 14.4 | 10.5 | 9.0 | 8.9 | 7.2 / 7.0 |
| harmonic / percussive | 10.4 dB | 10.6 | 8.5 | 10.6 | 9.8 | 10.9 / 13.0 |
| voice minus music (stems, LU) | −0.3 | 0.0 | +1.0 | +4.0 | −2.1 | +0.7 / +1.8 |
| start / end | full level at 0 s, hard cut at the end | sparse start, riser, drop at 5 s, hard cut | drops and fills, hard cut | full level, hard cut | full level, hard cut | 2.5 s rise, faded tail |

### Production traits, in short

- **Genre.** Slowed + reverb dreamy/ethereal electronic: the "sad edit audio" sound.
- **Instrumentation.**
  - A sub bass on the roots, the loudest element by far.
  - An eighth-note pulsing chord pluck or keys, with maj7/add9 voicings in octaves 3–5.
  - A light pad wash.
  - Drums are absent, or limited to fills.
- **Texture.**
  - Long reverb: onsets decay only 0.2–1 dB in 250 ms.
  - Steady density, near mono, and a 5 kHz wall.
  - Detuned by the speed change.
- **Tempo feel.** About 110 bpm eighths, one chord per bar, an 8.6 s four-bar loop.
- **Mix position.** The music is about as loud as the voice, and is not ducked.
- **Structure.** Kosher, Maxim and the reel loop the full texture throughout. Swiss and Golf add a noise riser into a
  "drop".

### The playlist (Penn/entrepreneur parody)

The public embed page of Spotify playlist `37i9dQZF1E8P1wxxteIASF` was read once with plain HTTP, for metadata only. It
is titled *"still love you – super slowed + reverb Radio"* and lists 50 tracks. Every second title carries "slowed",
"super slowed + reverb" or "decay version". The artists include GLM-RST, Cult Member, LÖVI, simvlacrvm, wiv, zetuv,
Gygas, Kaikobad, 9T4, 1aevne, erei and Nvrtheless.

From general knowledge of these artists and the titles, this is the same family as the references, a little darker and
slower: **slowed + reverb ethereal / dreamy melancholic electronic** ("edit audio"). It has:

- airy synth chords and pitched-down, wordless vocal textures;
- deep sub or 808 bass;
- soft, muffled breakbeat or garage-style drums on some tracks;
- heavy hall reverb, a lo-fi low-pass, and a 75–120 bpm feel after slowing.

No Spotify audio was fetched, recorded or played.

## What ours got wrong (`samples/met-me-bed-wharton.mp4`, `samples/maxim-demo-1.mp4`)

1. **No pulse.**
   - The references are driven by an eighth-note chord pulse at about 110 bpm (onset autocorrelation 0.42–0.48).
   - Ours had long pad chords and a few random Rhodes notes: 1.7–3.5 onsets/s and no loop structure.
2. **Harmonic rhythm too slow.** Ours changes chord every 3.2 s (76 bpm bars, 3.5 changes per 10 s). The references move
   about every bar, with the bass moving inside the bar (9–10 per 10 s).
3. **Bass in the wrong octave.**
   - Ours peaks in the C2 octave (65–130 Hz), with 20–60 Hz at −9 to −12.5 dB.
   - The references put nearly all their energy in the C1 octave (33–65 Hz), with 20–60 Hz at −2 to −3 dB.
4. **Too much low-mid.** Our pads put −4.2 dB in 250–500 Hz, against about −11 in the references: a boxy, "organ" body.
5. **Noise ambience.** Ours had band-limited noise ("room tone") under the bed. The references have none. Their pauses
   are full of music, not air.
6. **Too wide.** Our correlation was 0.64, against 0.80–0.93.
7. **Wrong envelope at the edges.** Ours rose over 2.5 s and faded. The references start at full texture and hard-cut.
   We keep a short fade (−2 dB rise over 1.5 s, 0.25–1.5 s outro) so nothing clicks.
8. **Not "slowed".** Ours sat on concert pitch with crisp transients. The references are detuned and smeared by a speed
   change and long reverb.
9. **The overall profile distance confirms this.** On a 24-feature distance to the reference average (timbre, spectrum,
   pulse and dynamics; no melody), the references themselves score 0.26–0.59. Our old beds score **1.35–1.77**.

## Ways to make music of that quality, evaluated

| route | licence (read) | result on this Mac |
|---|---|---|
| **ACE-Step 1.5 turbo** (local text-to-music) | Code is MIT (repo `LICENSE`). The weights repo `ACE-Music/Ace-Step1.5` is `license: mit` on its model card, which also says *"You can strictly use the generated music for commercial purposes"* and that the model was trained on licensed and royalty-free data. **Accepted.** One caveat: a Hugging Face discussion asks for an explicit LICENSE file in the weights repo. | Installed from the official GitHub repo with `uv sync`. Downloaded the turbo DiT, VAE and Qwen3-Embedding (5.9 GB, safetensors). Before the reboot it generated 40–60 s pieces in **7.7–30.7 s each**, after a 6–80 s model load. The raw outputs measured 1.6–2.0 on the profile distance: they had drums despite the prompt, 8–10 kHz hats and song endings. After the reboot the first run (fp32 + native MLX copy) **drove free memory to 14 % and memguard killed it** (job RSS 0.6 GB; the model memory sits in Metal, not RSS). The runner now loads the DiT in bfloat16 on MPS without the extra MLX copy and empties the cache per track, but this lower-memory path **has not been run**: memguard then refused to start any heavy job, because swap stayed above 3 GB after the kill (3.9 → 3.2 GB over the session). |
| Meta MusicGen / AudioGen, MAGNeT | Code is MIT. Weights are **CC-BY-NC 4.0**. | **Rejected**: the weights forbid commercial use. |
| Stable Audio Open | Stability AI Community License. Commercial use needs registration and has a revenue cap. | **Rejected**: it needs a sign-up and does not clearly allow free commercial use. |
| **CC0 recordings** (OpenGameArt, licence field read on each page) | CC0 1.0 | Ten candidates were screened. Eight were downloaded to `~/VideoStudio/dl/oga/` (37 MB) and run through our slowed + reverb chain. Accepted: *Drifting* (symphony), *Midnight Drive* (congusbongus), *Liquid Flame* (Of Far Different Nature; cutscene and hustle only), *nighum* (cinameng). Rejected for closeness: *Lost in the Snow Wave*, *Dreamlike State*, *Sleepy Clouds*, *Deep dive*. FreePD has closed (its site is a shutdown notice). |
| **Upgraded synth** ("dreamwave", numpy, in `music_library.py`) | Our own code, so original. | **2–3 s per bed**. Written to the measured arrangement: an eighth-note pluck chord pulse with accents, timing jitter and an inversion move at half-bar; sub bass on root → fifth → octave; a pad with a soft quarter-note pump; a sparse seeded bell figure; and a muffled half-time breakbeat for `hustle-slowed` only. It is rendered three times, and the middle pass is the loop, so its reverb tails wrap seamlessly. Then the same slowed + reverb chain is applied. |

**The slowed + reverb chain** (`slowed_reverb`), applied to every source:

1. Resample to play at 0.80–0.88 of the speed, which lowers pitch and tempo together.
2. Convolution hall: a synthetic stereo IR, RT60 2.6–3.4 s, 25–40 % wet.
3. Match-EQ to the 3-band-smoothed long-term third-octave spectrum of the reference music stems, capped at ±8 dB. This
   uses spectral balance only, with no song-specific notches.
4. An 8th-order 5–6 kHz wall, plus "air" (band noise at 3–10 kHz, 42 dB under the music) for the synth.
5. A mid/side width of 0.5–0.6, then a peak of 0.6.

**The choice.**

- **The library's default is the dreamwave synth.**
  - It measures closest, and it is unlimited, instant, deterministic and fully original.
  - On the independent 24-feature librosa distance its loops score **0.55–0.88**, against 0.26–0.59 for the references
    and 1.35–1.77 for the old bed.
  - In the final mixes the beds score 0.64 (met-me Wharton) and 0.76 (maxim demo).
- **CC0 recordings are a real-performance alternative.** They score 0.89–1.26 on the 24-feature metric. Their worst
  terms are a slower harmonic rhythm and a plucky decay. Two per mood are among the candidates, so the user can choose
  by ear.
- **ACE-Step stays wired** (`music_library.py build --mood X`, always through memguard). It can be used once the
  machine's swap clears.

## Originality gate

- **What it compares.**
  - Centred chroma: each pitch class's mean over the clip is removed, so the key does not count; only the chord and
    melody movement remains.
  - Two bands: harmony (80–1000 Hz) and melody/top line (400–2500 Hz).
  - 0.2 s frames, 8 s windows, all 12 transpositions, and tempo scales 0.80–1.25.
  - Every candidate's loop is compared against every reference music stem.
- **Calibration on known pairs.**

  | pair | score |
  |---|---|
  | The same song re-used across references (Kosher vs Swiss, Golf, Maxim) | **0.49–0.72** |
  | Unrelated music (old bed vs references) | **0.23–0.35** |
  | Without centring, everything scores 0.97+ | useless |

- **Threshold.** `ORIGINALITY_MAX = 0.42`, the midpoint, with a 0.07 margin either side.
- **Results.** Accepted beds score 0.27–0.41. The gate rejected:
  - one synth bed (`hustle-slowed-dw-s1`, 0.43);
  - one synth bed (`maxim-dw-s4`, 0.446);
  - CC0 *nighum* in the maxim chain (0.455);
  - CC0 *Liquid Flame* in the cutscene chain (0.428).
- **Re-checking.** `music_library.py check <file> --refs <stems>` re-runs the gate. `music_library.py regate`
  re-applies the thresholds to stored scores.
- **Prompts.** ACE-Step prompts use genre, instrument, tempo and mood words only, never artist, title or lyric.

## What was built

| piece | what it does |
|---|---|
| `engine/music_library.py` | Holds the moods (`cutscene`, `maxim`, `hustle-slowed`, with aliases `kosher`/`met-me`, `ps2-cutscene`, `hustle`/`penn`/`slowed`). Also: the slowed + reverb chain, the dreamwave synth, ACE-Step through memguard, CC0 import with a licence check, loop finding (whole bars on the beat grid, most similar 2 s after both points, no dips), equal-power loop tiling, the closeness and originality gates, and the manifest, `CREDITS.txt`, deterministic pick and studio bed. |
| `engine/music_acestep_run.py` | Runs ACE-Step from its own venv: offline, turbo, no LM, bf16 on MPS. |
| Library location | `~/VideoStudio/assets/music/`. It holds `manifest.json` (recipe or prompt, model, licence, seed, bpm, loop, closeness, originality, features), `CREDITS.txt`, and one FLAC per bed in a folder per mood. |
| `studio.py cmd_music` | For `"mood": "cutscene-bed"`, the bed comes from the library. The mood follows the director style (met-me → cutscene, ps2-cutscene → maxim) or `music.bed`. `music.track` pins a track. `music.generate: true` renders a fresh dreamwave for the project at render time (about 3 s). Picks are deterministic per title, director x and seed, over the 4 closest accepted beds. The chosen track and its credit go to `audio/music.json`. With no library, it prints one line and falls back to the old synth bed. The word-timed ride is the same `music_sting.ride_gain`, so the level solve, loudness and every audio QA gate work unchanged. |
| `audio_profiles.py` | `"bed": "auto"` documents the key. |
| `engine/tests/test_music_library.py` | 16 tests: tiling seams, whole-bar loops, bpm, selection and pinning, mood mapping, ride and end, render-time generation, the no-library reason, credits, the licence gate, re-gating, the originality gate (catches a 10 %-slowed copy), synth determinism, and the studio fallback (exactly one printed line) and library path. |

## Commands

```
python engine/music_library.py list
python engine/music_library.py build --source synth --mood cutscene --n 6 --seed 1 --refs <music stems dir>
python engine/music_library.py build --mood cutscene --n 4 --refs <dir>          # ACE-Step via memguard
python engine/music_library.py import --mood maxim --file x.mp3 --title T --author A --url U --licence CC0 --refs <dir>
python engine/music_library.py render --mood cutscene --track cutscene-dw-s3 --seconds 30 --out bed.m4a
```

## What still differs

- **Not judged by ear.** Nobody has listened to these beds. Closeness is measured on timbre, spectrum, pulse and
  dynamics. A person should choose among `samples/music2/*.m4a`.
- **The synth is a synth.** The dreamwave bed is numpy oscillators. It has the right arrangement, register and
  production profile, but not the sound-design depth of a produced track. Its remaining measured gaps:
  - a stronger, more regular pulse (autocorrelation about +0.15);
  - a higher harmonic/percussive ratio, i.e. cleaner and more tonal;
  - slightly less 4–8 kHz.
- **No riser or drop.** The Swiss and Golf structure (a noise riser into a drop) is not reproduced. Our beds are steady
  loops, like Kosher, Maxim and the reel.
- **Endings.** We still fade over 0.25–1.5 s instead of hard-cutting.
- **ACE-Step quality untested after the reboot.** Before the crash, its raw outputs measured farther from the profile
  than the synth (1.6–2.0 before post-processing). Whether the slowed + reverb chain brings them under 0.9 is untested.
- **CC0 recordings were judged by measurement only.** Their style, ear-wise, is unknown.
