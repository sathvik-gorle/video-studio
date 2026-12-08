# Maxim / PS2-cutscene audio: measurements and the `ps2cutscene` profile

The goal was to make the PS2-cutscene shorts sound like the reference videos: three "you met me at a very X time in my
life" monologues and one Luca Maxim PS2-style short, with nothing odd in the sound. This page covers the audio only.

The references were analysed privately and offline. None of their audio, music or voice is in the repo or in any output.
They were not used as TTS reference audio and no voice was cloned. The music bed is original. Its chords, tempo and
instrument were picked to fit the measured *character* (dark, slow, lo-fi, no drums), not the song used in the references.

## Method

- **Loudness**
  - ffmpeg `ebur128` gives integrated loudness (I), LRA and true peak.
  - Sample peaks and clipped samples come from the decoded 48 kHz float.
- **Words**
  - Transcribed with the local whisper (mlx `large-v3-turbo`), which gives per-word timestamps.
  - Pauses are the gaps between words longer than 0.12 s.
  - Articulation rate is words per second of speech. Whole rate is words over the span from the first word to the last.
- **Voice over music**
  - The K-weighted (BS.1770) level of the speech frames minus that of the pauses inside the read.
- **Spectra**
  - The Welch spectrum is computed separately on speech frames and on gap (music-only) frames.
  - Results are reported as band shares in dB, with 99 % and 99.9 % roll-off.
  - Gap flatness is spectral flatness, from 100 Hz to 4 kHz.
- **F0**
  - YIN on speech frames, band-passed to 85–900 Hz so it does not lock onto the bed's bass.
  - The references always have music under the voice, so treat their F0 numbers as approximate.
- **Stereo**
  - L/R correlation, and the side level relative to the mid.

The scripts were kept outside the repo, and Python read the downloaded files with `-I`.

## Per-clip measurements

| measure | ref mountain | ref Swiss | ref golf | ref Maxim | ours before: wharton / finals | **after: wharton / finals** |
|---|---|---|---|---|---|---|
| integrated loudness (LUFS) | −24.7 | −21.5 | −12.4 | −10.8 | −13.9 / −14.1 | **−14.0 / −14.0** |
| true peak (dBTP) | −10.0 | −8.6 | +0.2 (clips) | +0.2 (clips) | −1.2 / −1.2 | **−1.2 / −1.2, 0 clipped** |
| LRA (LU) | 1.1 | 4.3 | 2.6 | 1.1 | 2.7 / 2.2 | **1.5 / 2.1** |
| first word at | 0.0 s | 0.0 s | 0.0 s | 0.0 s | 0.36 s (silent first 0.25 s, −70 dB) | **0.0 s** |
| after last word | 0.04–1.24 s, music not faded (hard cut) | | | | 4.4 s fade | **1.41 / 1.38 s** (0.3 s+ outro fade) |
| articulation (words/s) | 3.47–3.83 | | | | ~2.8 | **3.41 / 3.55** |
| whole read (words/s) | 2.45–3.8 | | | | 2.37 / 2.51 | **3.12 / 3.08** |
| sentence pauses | 0.14–0.48 s, plus an occasional 1.1–2.1 s beat | | | | 0.34–1.02 s | **0.26–0.78 / 0.16–1.14 s** |
| speech minus pauses, K-weighted | 2.4 / 2.7 / 3.2 / 4.1 dB (bed nearly at voice level, from 0 s, no audible ducking) | | | | 16.6–23.8 dB (no music under the read) | **3.1–3.8 / 3.2–4.1 dB** (measure / QA gate) |
| music gain moves | none evident | | | | **12.2 / 12.5 dB per 0.25 s** (sidechain pumping) | **1.1 / 0.9 dB per 0.25 s** (1.5 dB ride) |
| F0 median / SD | 145–168 Hz / 4.0–5.9 st | | | | 118 Hz / 2.0–2.1 st (monotone) | **158 / 162 Hz, 4.1 / 2.7 st** |
| voice 99 % / 99.9 % roll-off | 2.8–3.5 kHz / 4.3–5.7 kHz | | | | 14 kHz full band | **3.5 / 3.4 kHz, 5.4 / 5.0 kHz** |
| voice 4–8 kHz share | −24 to −27 dB | | | | | **−22.0 / −23.4 dB** |
| bed 0–100 / 100–300 / 300–1k Hz | −2..−5 / −6..−9 / −6..−8.5 dB | | | | (no bed) | **−2.3 / −11.2 / −5.5** and **−1.8 / −12.0 / −6.6** |
| bed 1–2k / 2–4k / 4–8k Hz | −11..−15 / −11..−17 / −15..−26 dB | | | | | **−14.5 / −17.7 / −24.5** and **−14.3 / −18.5 / −26.1** |
| bed 99 % / 99.9 % roll-off | 3.3–4.1 kHz / ~5 kHz | | | | | **2.8 / 5.2 kHz** and **2.5 / 4.9 kHz** |
| bed flatness | 0.54–0.60 | | | | | **0.55 / 0.57** |
| bed onsets / tempo | 0.04–0.43 strong onsets/s, no drums, ~72–78 bpm (weak) | | | | | 76 bpm pads and keys, no drums |
| stereo correlation / side vs mid | 0.82–0.93 / −10 to −14.6 dB | | | | | **0.87 / 0.92, −11.6 / −13.6 dB** |
| 8–16 kHz in pauses | n/a (lo-fi) | | | | **−48 dBFS hiss band** | **−70 / −72 dBFS** |
| clicks at voice joins | | | | | none | none |
| A/V offset (word timing vs audio) | | | | | 7–40 ms | **median 14 / 21 ms, worst 22 / 34 ms** |

The first four columns are references and the last two are ours. Where a reference cell is empty, the range in its row
covers all four references.

## Target profile (`ps2cutscene`)

- **Voice**
  - Mid-pitched male: F0 about 140–165 Hz, with lively intonation (SD 3.5–6 st).
  - Brisk: about 3.5 words/s of articulation and 2.8–3.5 words/s over the whole read.
  - Dry, with a lo-fi top: nothing much above about 5.5 kHz, and the 4–8 kHz band 22–27 dB down.
- **Pacing**
  - The first word lands within about 0.1 s.
  - Sentence gaps are 0.2–0.5 s and uneven.
  - One longer beat (about 0.7–1 s) before the closing "you met me at…" line.
  - About 1–1.4 s after the last word.
- **Music**
  - A continuous, dark, slow (about 76 bpm) bed with no drums.
  - It starts at 0 s, sits 3–4 dB (K-weighted) under the speech, and does not duck audibly.
  - Lo-fi: rolls off by about 5 kHz, with a strong sub and low-mid. Near-mono stereo, correlation about 0.85–0.93.
- **Master**
  - −14 LUFS, true peak ≤ −1 dBTP, LRA ≤ 6 LU.
  - The references range from −24.7 to −10.8 LUFS and two of them clip. We master to the platform norm instead of
    copying that.

## Weird audio found in ours, and the root-cause fix for each

| finding | root cause | fix |
|---|---|---|
| Music pumped 12 dB per 0.25 s, ducked about 11 dB inside the closing line, then swelled 11 dB after the last word. | `sidechaincompress` ducker keyed on the voice | New `"duck": "ride"` mode. The bed is built with a deterministic, word-timed, raised-cosine dip of 1.5 dB (`music_sting.ride_gain`). The mix graph has no sidechain. The QA gate `ducking pumping` reconstructs the gain trace and fails above 3 dB per 0.25 s. |
| No music under the read (pauses were digital zero or −35 to −48 dB room tone); the old sting faded in and out. | The met-me spec used a short sting file | Original continuous bed, `music_sting.synth_bed`: Em9–Cmaj7–Gmaj7–Dsus2 loop, a lift under the closer, a home chord after the last word, and ambience per set. Its gain is solved from the stems so speech sits 4 dB over the pauses (`audio_qa.bed_gain_db`). |
| Voice-over-music came out wrong at first: 2 dB, then 6 dB. | The level solve ignored the voice-bus compressor (−5.7 dB). It also took a mono reference from ffmpeg `-ac 1`, which *sums* L+R (+3 dB). | The solve runs the voice through the same `VOICE_CHAIN` as the mix and averages the music channels. |
| 0.35 s of dead air before the first word | `cmd_tts` used a fixed lead-in of 0.35 s and a scene head of 0.18 s | `leadIn` / `sceneHead` spec keys. The profile sets 0.06 s / 0.08 s, with `sceneTail` 0.08 s. |
| 4.4 s left after the last word | Spec `endTail` / `endHold` | Recommended 1.0 s. The QA gate `ends after last word` fails above about 1.9 s for this profile. |
| Metronomic gaps between lines | Same pause after every line | Deterministic jitter of 0–0.2 s per line (seeded by the line text), plus a 0.7 s `closerBeat` before the closing line |
| Bright SFX (typing at 11.6 kHz 99 % roll-off) against a lo-fi mix | SFX rendered full band | `sfx.lowpass` (6 kHz in the profile): an FFT low-pass in `sfx.render_track` |
| Hiss band at 8–16 kHz in the pauses (−48 dBFS) | Bed reverb and noise content above the voice band | A bed low-pass at 6.5 kHz plus an 8th-order wall. The QA gate `hiss band in pauses` (order-16 measurement) requires ≤ −60 dBFS. |
| Bed stereo far too wide (correlation 0.36) | Wide pad detuning | Mid/side width 0.45 in `synth_bed` (`BED_MIX["width"]`). Correlation is now 0.87–0.92. |
| Monotone, slow, low voice (118 Hz, 2.1 st, 2.8 words/s) | `cutscene-monologue` preset | `maxim-monologue`: Kokoro am_michael/am_fenrir 50/50 at 1.22×, with the `maxim` EQ (band-limit 16 kHz, HP 80, −1 dB at 210 Hz, +1.25 dB at 1.5 kHz, LP 5.2 kHz). Its Qwen twin is `natural-maxim`. |
| Checked and found clean: no clicks at voice joins, no clipping, A/V offset under 40 ms | | These are now guarded by QA gates. |

## Selecting it

| what to set | keys |
|---|---|
| Spec key | `"audio": "ps2cutscene"`. Aliases: `"maxim"`, `"ps2-cutscene"`. For the Qwen natural voice, use `"audio": {"profile": "ps2cutscene", "voice": "natural"}`. |
| Voice presets | `maxim-monologue` (Kokoro) and `natural-maxim` (Qwen3-TTS). `STYLE_VOICES["maxim"]` and `STYLE_VOICES["ps2-cutscene"]` use `maxim-monologue` as narrator. |
| Defaults the profile fills | Music `{"mood": "cutscene-bed", "ride": 1.5}`, sfx `{"style": "retro", "lowpass": 6000}`, `leadIn` 0.06, `sceneHead` 0.08, `sceneTail` 0.08, and a per-scene `pause` (jitter and closer beat) |

Explicit spec keys win. A director that sets `music` (for example a sting file) or `voice` overrides the profile's
music or voice. Leave them out to get the bed and the maxim voice. Set `endTail` and `endHold` to about 1.0.

Profile values live in `engine/audio_profiles.py`, the bed in `engine/music_sting.py`, the gates in `engine/audio_qa.py`
and the tests in `engine/tests/test_audio_qa.py`.

## What still does not match

- **Naturalness.** Naturalness was not judged by ear. Every number above is objective, and a person should listen
  before this is called final.
- **Ending.** The references hard-cut with the music still playing. We fade over about 0.3–1 s. This is a deliberate
  choice, so the ending can't produce a click.
- **Loudness.** The references range from −24.7 to −10.8 LUFS, and two clip. We master to −14 LUFS with a −1 dBTP
  ceiling.
- **Voice.**
  - Kokoro voices are smoother and less breathy than the reference voices.
  - Finals' F0 SD (2.7 st) is below the reference range (4–6 st). The F0 figures for both sides are contaminated by music.
- **Voice reverb.** Whether the references use reverb on the voice could not be determined, so the voice is kept dry.
- **Bed spectrum.**
  - 100–300 Hz is about 2–3 dB lower than the references.
  - The 99 % roll-off is slightly lower (2.5–2.8 kHz against 3.3–4.1 kHz).
  - Ambience per set is band-limited noise, chosen by guesswork rather than measured.
- **Pauses.** The longest pauses (0.74–0.8 s and 1.14 s) are a little longer than the references' typical gaps. Those
  come from Kokoro's own sentence pauses inside multi-sentence lines.
