# Voices for viral shorts: PS2 low-poly parodies, "in this town" stories, cutscene monologues (V-VOICE2, 2026-12-08)

Code: `engine/voice/` (presets, dsp, kokoro_engine, render, glue). Tests: `engine/tests/test_voice.py`.
Samples: `samples/voice2/` (same three original lines per preset, a 20 s dialogue, two monologues).
All numbers below were measured by scripts. Nobody listened to the output, so "sounds like" claims are unverified.

Grades: **[C]** confirmed (read on a page, or measured by us) · **[S]** search-engine summary of a page we could not
read · **[G]** our guess or inference.

---

## 1. What the viral videos use

### 1.1 Confirmed

- **The target format is the "You met me at a very ___ time in my life" cutscene monologue** [C]. The owner sent three
  reference TikToks (kept outside the repo, analysed privately, never used as a voice reference). One is from the
  account the owner mentioned (Kosher Capital, a trading-parody account); the others are a ski/Swiss one and a
  robot-golf one. Format: one male character in a PS2-cutscene-looking 3D world speaks a deadpan first-person
  monologue to camera for 15–30 s, ending on "You met me at a very X time in my life", with a music bed.
- **Measured on the three references** [C] (16 kHz and 44.1 kHz decodes; music sits only 2–3 dB under the voice,
  so pitch numbers are approximate):

  | | Mountain house | Swiss ski | Robot golf |
  |---|---|---|---|
  | Words / s (first to last word, pauses included) | 3.80 | 2.45 | 2.42 |
  | Pauses after sentences (s) | 0.16–0.38 | 0.18–1.78 | 0.28–2.08 |
  | Voice energy below which 99 % / 99.9 % lies | 3.1 / 4.3 kHz | 3.2 / 5.3 kHz | 3.4 / 5.5 kHz |
  | 2–4 kHz / 4–8 kHz share of energy | −15 / −27 dB | −17 / −25 dB | −16 / −24 dB |
  | Median F0 (music-contaminated) | ~110 Hz | ~135 Hz | ~130 Hz |
  | First word | 0.0 s | 0.0 s | 0.0 s |

  So: a low-to-mid male voice, short declarative sentences, **uneven** pauses (sometimes 1–2 s), a **dull** top end
  (almost nothing above 5 kHz; typical of AI-video-model audio and low-bitrate re-encodes), no obvious room.
- **The references look AI-video-generated** [G, strong]: the visuals and the dull, band-limited voice are consistent
  with text-to-video models that generate speech natively (Veo 3 / Sora 2 class). Veo 3 renders multi-character
  dialogue with native audio [S: https://www.aol.com/articles/tested-openai-sora-2-vs-205644706.html]; reviewers
  call Sora 2's dialogue flat, "as if sleep-talking" [S: same]. If so, the voices are not a named TTS voice at all.
- **No source names the voice** of PS2 parody shorts, "in this town" shorts or this monologue format. Searches for
  the format, the account, "what voice is this", Reddit threads and tutorials returned nothing specific [C: searches
  logged in §5].
- **Popular stock AI voices on social video** are ElevenLabs Brian, Liam, Adam (male) and Jessica, Matilda, Sarah
  (female), per ElevenLabs' own help page (self-promotional, no usage data)
  [C: https://elevenlabs.io/docs/help-center/product/voices/voice-library/what-voices-are-popular-on-tik-tok-you-tube-and-social-media].
  ElevenLabs' blog also names "Peter" as a bold narrator example
  [C: https://elevenlabs.io/blog/why-ai-narrator-voices-are-dominating-tiktok-and-instagram-in-2025]. All are paid
  cloud voices; we do not use or imitate them.
- **"In this town" narration** is described as flat and calm: "the narrator never sounds excited, whatever the town
  gets up to" [C: https://oakgen.ai/blog/in-this-town-roblox-meme-ai-video]. A Roblox-narration page says a
  particular female narrator voice is the "unofficial voice of Roblox TikTok" without naming it
  [C: https://robloxnarrationscriptautoread.pages.dev/].
- **Reference skills don't fix a voice**: NurMohammadDuari/lowpoly-shorts-skill says "ElevenLabs or any
  text-to-speech" [C: https://github.com/NurMohammadDuari/lowpoly-shorts-skill]; wickdninja/tts defaults to local
  Kokoro [S]. Our earlier research (`lowpoly-trends.md`, `shorts-entertainment.md`) has the pacing numbers
  (stories 3.4–4.7 words/s, no pause > 0.8 s except before a punchline).
- **"Slowed + reverb"** is a music treatment (80–90 % speed, 2.5–4 s reverb, ~30 % wet) [S:
  https://speechgen.io/en/effect/slowed_reverb/], applied to the music bed, not the voice. The references' voices are
  dry.

### 1.2 Guesses
- [G] PS2 hustle parodies are mostly AI-video generations (native audio) or ElevenLabs stock narrators layered on
  low-poly renders; the "PS2" feel of the audio is the dull, band-limited, slightly compressed sound, not an effect
  anyone names.
- [G] "In this town" shorts use either a flat ElevenLabs/CapCut stock narrator or the creator's own voice.

---

## 2. What we built (all local, stock Kokoro voices + DSP, nothing cloned)

### 2.1 New engine features
- **Timbre/prosody split voices** (`kokoro_engine.pack`): `"T/P"` takes the decoder (timbre) half of Kokoro's
  256-dim style vector from blend T and the predictor (pitch level, intonation, rhythm) half from blend P. Measured:
  prosody sets the pitch and its flatness, timbre keeps the voice colour, intelligibility unchanged (ASR WER at the
  floor for every pair tried). E.g. `am_liam/am_onyx` moves Liam from 122 Hz / 4.3 st SD to 88 Hz / 2.5 st SD.
  am_onyx and bm_daniel (and bf_emma for female) have the flattest prosody of the stock voices.
- **`flat`**: ? and ! are read as statements (monotone NPC reads), in the cache key.
- **`pause_var`**: sentence-end pauses vary by up to ± this fraction, deterministically per line.
- **`gate_db`**: the per-preset threshold under which pause interiors become digital zero (default −48).
- **New fx** (`dsp.py`, numpy only, every one maps digital silence to digital silence):
  `ps2` (22.05 kHz band-limit, keyed 12-bit crush, light saturation, small gated room), `cutscene` (same, warmer,
  bigger room), `npc` (16 kHz band, 300 Hz–6 kHz "console speaker", 10-bit crush, tiny room), `doc` (small dry
  interview room), `bro` (close saturated podcast mic), `dry` (the reference tilt: 16 kHz band-limit + 5.2 kHz
  low-pass, no room), `room`; chains `"a+b"`. The room is **gated** (keyed by the dry voice, closes ~50–70 ms after
  each word) and the bit-crush error is **keyed** to loud passages, so neither leaves hiss or a noise-like wash
  between words.
- Old presets are unchanged (same cache keys; `explainer` untouched).

### 2.2 New presets (`engine/voice/presets.py`)

| Preset | Voice | Role |
|---|---|---|
| `cutscene-monologue` | `am_michael:0.5+am_fenrir:0.5/bm_daniel:0.6+am_onyx:0.4`, 0.95×, pause 1.9, var 0.6, `dry` | The reference format: calm, low, dry, slightly bored |
| `cutscene-friend` | `am_puck/am_eric`, 1.08×, `dry` | Contrasting friend, +6 st, livelier |
| `ps2-narrator` | `am_fenrir/am_onyx`, 0.92×, −0.5 st, `cutscene` | Deep flat game-cutscene narrator |
| `ps2-npc` | `am_puck/bm_daniel`, flat, `npc` | Flat background NPC |
| `finance-bro` | `am_eric:0.5+am_puck:0.5/am_eric`, 1.15×, `bro` | Overconfident hustle voice |
| `mockumentary` | `bm_george/bm_daniel`, `doc` | Dry British documentary narrator |
| `town-narrator`, `town-narrator-f` | `am_michael+am_liam/bm_daniel`, `af_sarah/bf_emma`, flat, 1.22–1.25× | "In this town" narrators |
| `ps2-hero`, `ps2-boss`, `ps2-sidekick`, `ps2-intern`, `ps2-heroine`, `ps2-bright`, `ps2-npc-f`, `ps2-elder` | see file | Cast, all `ps2`/`npc` lo-fi |

Each preset carries measured `f0`, `sex` and `accent` metadata. `presets.too_close()` and `presets.cast_for(style,
n)` pick cast voices so no two voices in one video share sex, accent, effect chain and pitch within 1.5 st.
`presets.STYLE_VOICES` / `for_style()` map every low-poly style id in `lowpoly-presets.json` to a narrator preset and
a cast order (`mockumentary-cutscene` / `ps2-cutscene-monologue` → `cutscene-monologue` + `cutscene-friend`).

### 2.3 Measurements (same three lines; `samples/voice2/NN-<preset>.m4a`)

Words/s excludes pauses > 0.55 s. Gap floor = mean power of audio quieter than −40 dBFS (10 ms) inside the pauses
between words (130–500 ms); "HF" = the same above 4 kHz (the hiss band). −240 = digital zero. RTF = synthesis
seconds per second of audio (M-series, 8 threads, other agents running).

| Preset | w/s | F0 Hz | F0 SD st | Gap floor dB | HF dB | RTF | WER |
|---|---|---|---|---|---|---|---|
| cutscene-monologue | 3.11 (2.8 whole read) | 108 | 2.85 | −240 | −85.8 | 0.11 | 0.024 |
| cutscene-friend | 3.14 | 157 | 4.24 | −64.2 | −88.3 | 0.12 | 0.024 |
| ps2-narrator | 2.63 | 85 | 2.74 | −67.4 | −81.6 | 0.15 | 0.024 |
| ps2-npc | 2.94 | 128 | 4.01 | −71.0 | −80.7 | 0.12 | 0.024 |
| finance-bro | 3.46 | 157 | 3.64 | −62.6 | −74.7 | 0.14 | 0.024 |
| mockumentary | 2.81 | 123 | 3.12 | −69.9 | −78.3 | 0.16 | 0.024 |
| town-narrator | 3.48 | 124 | 2.61 | −70.3 | −76.4 | 0.12 | 0.024 |
| town-narrator-f | 3.48 | 183 | 2.51 | −72.3 | −71.0 | 0.13 | 0.024 |
| ps2-hero / boss / sidekick | 2.62 / 2.52 / 2.81 | 128 / 81 / 173 | 5.1 / 4.5 / 5.3 | −62.3 / −79.9 / −76.4 | −77 / −76 / −77 | 0.12–0.15 | 0.024 |
| ps2-intern / heroine / bright | 3.41 / 2.69 / 2.98 | 141 / 146 / 198 | 4.7 / 4.7 / 5.0 | −73.1 / −67.9 / −86.0 | −75 / −79 / −77 | 0.13–0.15 | 0.024 |
| ps2-npc-f / elder | 3.01 / 2.35 | 185 / 150 | 3.9 / 5.6 | −75.5 / −71.4 | −66.6 / −71.9 | 0.12–0.14 | 0.024 |
| *old:* deadpan | 2.51 | 108 | 3.93 | −240 | −73.2 | 0.13 | 0.024 |
| *old:* narrator-warm-male | 2.63 | 117 | 4.07 | −58.3 | −71.3 | 0.12 | 0.024 |
| *old:* hype | 3.14 | 112 | 4.27 | −58.0 | −70.2 | 0.13 | 0.024 |
| *old:* villain | 2.31 | 108 | 4.91 | −67.6 | −74.8 | 0.10 | 0.024 |
| *old:* duo-male / duo-sidekick | 2.77 / 3.13 | 117 / 117 | 4.1 / 4.3 | −56.9 / −56.9 | −70.1 / −71.6 | 0.13 | 0.024 |
| *old:* explainer | 2.98 | 197 | 5.23 | −69.2 | −78.3 | 0.13 | 0.024 |
| *old:* phonon-narrator (Miles) | 2.73 | 132 | 4.59 | −240 | −70.2 | 0.15* | 0.048 |

WER 0.024 is one word ("Brickhollow", invented) for every Kokoro preset. \*Phonon RTF includes whisper alignment.
Pause interiors are digital zero for every preset. Every new preset's gap floor is below the old presets' median
(−58.3 dB) and their worst (−56.9). In the hiss band, `ps2-npc-f` (−66.6) is 3.5 dB above the old range (−70 to
−78; the residue is sibilant decay of that voice, not noise); the rest are inside or below it.

The `cutscene-monologue` vs references: 4–8 kHz share −25.9 dB (refs −24 to −27), 99.9 % bandwidth 3.4–4.5 kHz
(refs 4.3–5.5), 2.79 words/s over the whole read (refs 2.42, 2.45, 3.80), sentence pauses 0.61–0.97 s (refs
0.16–2.08), F0 108 Hz (refs ~110–135, uncertain).

---

## 3. Engines compared

(Superseded for Qwen3-TTS by section 6: it is now installed as an optional local engine.)

- **Kokoro-82M** (kept, default): all new presets. Exact word/phoneme durations, so captions and lip sync keep
  model timing.
- **Phonon 31M (`ptts` 0.8.1)**: rendered Miles/Preston/Sir Bramwell/Russell through the new fx. No rate control,
  no prosody control, every English stock voice measured expressive (F0 SD 4.6–6.3 st), so it cannot make the flat
  narrator; ASR WER 0.048 vs 0.024; timing needs a whisper pass. **Recommendation: keep it as an optional engine**
  (167 MB, no torch, deterministic, already wired), but none of the new presets use it. Removing it saves 167 MB
  and the `ptts` dependency; nothing in the new work depends on it.
- **Not downloaded** (over the 2 GB budget or no gain on evidence):
  - Qwen3-TTS-12Hz-1.7B-CustomVoice (Apache-2.0, https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice): the
    only open model found with natural-language style instructions ("speak flat and bored"), but only the 1.7B
    (~2B params, ~4 GB BF16) has instruction control; 0.6B does not; no timestamps (would need our proportional /
    whisper alignment). Best candidate if the owner wants to go past Kokoro; needs a separate venv (mlx-audio) to
    avoid disturbing the studio venv.
  - KittenTTS / Pocket TTS / Soprano: smaller, no evidence they beat Kokoro for low male narrators.

**Downloads in this stream: none.** No packages installed, no models fetched.

---

## 4. Honest ranking (closest to the target sound first) and the gap

1. `cutscene-monologue` — matched to the references' measured rate, pauses and spectral tilt; flat, low, dry.
2. `ps2-narrator` — the deepest/flattest male read (85 Hz, 2.7 st SD) with a cutscene lo-fi room.
3. `town-narrator` / `town-narrator-f` — flattest reads at story pace (2.5–2.6 st SD, 3.5 w/s).
4. `finance-bro`, `mockumentary` — plausible character colours, less directly evidenced.
5. Old presets (`deadpan` etc.) are more sing-song (3.9–4.9 st SD) and full-band "clean TTS".

Remaining gap: Kokoro's male voices are graded C+ at best, so naturalness is the limit, not pitch or pace. Timbre/
prosody blends are not graded by anyone and may have artefacts we can't hear by script. Pitch shifts move formants
(bigger/smaller head, not a different person). Kokoro has no breaths, sighs or "bored" vocal fry, which AI-video
voices have. The references' pitch is uncertain (loud music bed). Someone needs to listen to `samples/voice2/`.

---

## 5. Searches run (Dec 2026)

PS2 AI parody voice / TTS; "in this town" narrator voice (ElevenLabs, Roblox, Reddit); Reddit "what AI voice"
PS2 TikTok; "Kosher Capital" PS2 / TikTok; Sora 2 / Veo 3 PS2 dialogue; ElevenLabs Adam popularity; CapCut TTS voice
lists; slowed + reverb voice; Claude skills for low-poly shorts voices; Qwen3-TTS model card. Pages read:
elevenlabs.io help + blog, oakgen.ai, robloxnarrationscriptautoread.pages.dev, github.com/NurMohammadDuari/
lowpoly-shorts-skill, huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice. Other results were search summaries:
https://knowyourmeme.com/memes/ai-ps2-filter · https://hooked.so/tools/low-poly-video-generator ·
https://www.atlascloud.ai/blog/tips/turn-photo-into-ps2-filter-character-video ·
https://www.pcgamer.com/software/ai/google-veo-3-users-long-to-immerse-themselves-in-the-cyberpunk-world-of-their-ai-generated-videos-seemingly-forgetting-entire-videogame-genre-already-exists ·
https://www.capcut.com/tools/text-to-speech

---

## 6. voice3 (2026-12-08): why the voices sound bad, clean variants, and a free natural engine

### 6.1 Reference repo and the paid engine (ruled out)

The user pointed at arnavjain9/study-video-studio (MIT; read only, nothing copied). Its natural voice is **Gemini
Flash TTS through OpenRouter** (`google/gemini-3.8-flash-tts`, 30 stock voices, $9 per 1M audio tokens = 25 tokens/s
≈ $0.0135 per audio minute on 2026-12-08: https://openrouter.ai/google/gemini-3.8-flash-tts,
https://aistudio.google.com/docs/pricing). **Ruled out: the owner uses nothing paid except Claude.** No code, key
handling or network calls for voice were added. Its free ideas were adopted for our local engines:
- plain `af_heart` at speed 1.0 with 0.5 s between sentences → preset `explainer-plain`;
- weighted Kokoro blends (`"af_heart:75,af_bella:25"` now also parses; `+` already worked);
- a persona per voice written like casting a person, not mood words → the `persona` of the natural presets;
- sparse inline vocal tags `<short pause> <long pause> <pause N> <breath> <sigh> <chuckle> <laugh>`: never in
  captions; on Kokoro/Phonon/Qwen they become real silence (0.5 / 1.2 / N / 0.3 / 0.45 / 0.3 / 0.4 s);
- per-line momentary style where the engine supports it → Qwen VoiceDesign mode (`"qmode": "design"` + line `style`).

### 6.2 A/B: raw Kokoro vs our presets vs ablations vs `*-clean` (same 4 lines each)

Lines: an explainer line, a story line, the town line, and the met-me closer ("…You met me at a very strange time in
my life."). Metrics (numpy, `ab/metrics.py` in the session scratchpad): F0 SD (semitones, prosody movement),
frame-to-frame F0 jitter (cents; "warble"), HNR (dB), whisper-large-v3-turbo WER, predicted PESQ and SI-SDR from
torchaudio SQUIM-objective (reference-free, 16 kHz, so it cannot see band-limiting above 8 kHz), words/s.

| variant | F0 SD st | jitter c | HNR dB | PESQ | SI-SDR | WER | w/s |
|---|---|---|---|---|---|---|---|
| cutscene: raw `am_michael` 1.0 | 4.2 | 35 | 10.0 | 3.40 | 21.7 | 0 | 2.8 |
| cutscene: preset `cutscene-monologue` | **3.2** | 26 | 9.4 | 3.90 | 25.2 | 0 | 2.8 |
| …preset without fx | 2.8 | 25 | 9.2 | 3.96 | 25.6 | 0 | 2.8 |
| …preset without T/P split | 4.6 | 30 | 10.6 | 3.98 | 25.7 | 0 | 2.5 |
| cutscene: `cutscene-monologue-clean` | 4.6 | 29 | 10.2 | 4.07 | 25.8 | 0 | 2.6 |
| finance: raw `am_eric` | 5.0 | 34 | 13.7 | 3.34 | 25.8 | 0 | 3.3 |
| finance: preset `finance-bro` | 5.0 | 32 | 12.4 | 3.68 | 25.0 | 0 | 3.7 |
| finance: `finance-bro-clean` | 4.7 | 28 | 12.2 | 3.82 | 25.0 | 0 | 3.4 |
| intern: raw `am_liam` | 4.7 | 33 | 8.9 | 3.64 | 22.8 | 0 | 3.3 |
| intern: preset `ps2-intern` | 5.1 | 33 | **7.4** | 3.69 | 23.2 | 0 | 3.8 |
| …preset without +2.5 st pitch | 4.6 | 28 | 7.8 | 3.66 | 23.6 | 0 | 3.6 |
| …preset without fx | 5.0 | 35 | 8.5 | 3.66 | 23.1 | 0 | 3.8 |
| intern: `ps2-intern-clean` | 4.8 | 25 | 10.7 | 3.64 | 21.7 | 0 | 3.3 |
| explainer: raw `af_heart` / `explainer-plain` | 6.3 / 6.2 | 33 | 12.9 / 13.1 | 3.59 / 3.58 | 24.0 / 24.8 | 0 | 3.2 / 3.1 |

Honest read:
- **The DSP is not what breaks them.** Intelligibility is perfect everywhere (WER 0), and the predicted quality of
  every preset is *higher* than the raw single voice (blending smooths Kokoro's single-voice quirks: PESQ 3.4 → 3.9
  for the cutscene voice). The lo-fi chains cost a little: `ps2` crush + saturation lowers HNR by ~1–1.5 dB (a
  slightly rougher, "hashy" sound), `bro` saturation adds high-band noise. Pitch shifting by resampling (+2.5 st on
  the intern) moves the formants too: a smaller head, not a younger person (HNR 7.4 vs 8.9 raw, the lowest of all).
- **What makes them sound bad is mostly prosody and Kokoro itself.** The T/P split (prosody from `am_onyx` /
  `bm_daniel`) is designed to flatten intonation and does: the cutscene preset's F0 SD 3.2 st vs 4.6 without the
  split. Combined with 1.9× pauses it reads as a lifeless, robotic monotone rather than "dry". Kokoro's male voices
  are graded C+ at best and all of them warble frame to frame (jitter 25–35 cents vs 21–26 for Qwen3-TTS below).
- No metric we can run measures naturalness directly: SQUIM-subjective (predicted MOS) gave 4.28–4.36 for every
  variant, Kokoro and Qwen alike, so it does not discriminate and its weights were deleted. Listen to
  `samples/voice3/` — the clean variants exist so this can be judged by ear.

### 6.3 Free local engines considered (Dec 2026)

| engine | licence | size | voices | verdict |
|---|---|---|---|---|
| **Qwen3-TTS 12Hz** (Alibaba, Jan 2026) | Apache-2.0 code + weights | 0.6B / 1.7B | VoiceDesign (text-described), CustomVoice (9 stock speakers + instructions; only 2 native English), Base (prompted) | **installed** |
| Chatterbox / Turbo (Resemble) | MIT | 350–500M | one default voice, otherwise needs reference audio; watermark; reported retired Aug 2026 | skipped (cloning-centric) |
| Orpheus 3B | Apache-2.0 fine-tune on Llama 3.2 (Llama licence) | 3B | 8 English presets, emotion tags | skipped (3B, licence chain, budget) |
| Dia / Dia2 | Apache-2.0 | 1–2B | voice drifts without an audio prompt | skipped |
| Pocket TTS (Kyutai) | CC-BY-4.0 + use terms | 100M | 26 presets from recorded voices | skipped (no evidence it beats Kokoro) |
| Supertonic 3 | OpenRAIL-M | 99M | presets | skipped (repo archived) |
| F5-TTS | weights CC-BY-NC | — | needs reference clip | **excluded (non-commercial)** |
| XTTS-v2 | Coqui Public Model Licence | — | cloning | **excluded (non-commercial)** |
| Fish Audio S2 Pro | research licence | 5B | cloning | **excluded (non-commercial)** |
| Piper | GPL-3 engine, per-voice licences | small | presets | skipped (older sound, archived) |
| Parler-TTS, MeloTTS, Sesame CSM, IndexTTS-2.5 | various | — | — | not pursued (older / non-commercial / cloning) |

Sources: https://github.com/QwenLM/Qwen3-TTS, https://huggingface.co/Qwen (model cards, apache-2.0),
https://www.yaps.ai/blog/best-local-tts-models (licence survey, 2026-10-10), https://micdrop.dev/blog/top-open-source-text-to-speech-models.

### 6.4 What was installed (all official sources; nothing in the studio venv)

| item | source | size | licence |
|---|---|---|---|
| venv `~/VideoStudio/tools/tts-qwen3/.venv` (Python 3.12, `qwen-tts==0.1.1`, torch 2.15.0, transformers 4.57.3, …) | PyPI | 1.37 GB installed | Apache-2.0 (qwen-tts), BSD (torch) |
| `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign` → `~/VideoStudio/models/qwen3-tts/` | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign | 4.52 GB | Apache-2.0 |
| `Qwen/Qwen3-TTS-12Hz-0.6B-Base` → same folder | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base | 2.52 GB | Apache-2.0 |
| SQUIM objective weights (evaluation only) → `~/VideoStudio/models/torchhub/` | download.pytorch.org (torchaudio pipeline) | 30 MB | BSD (torchaudio) |
| SQUIM subjective weights (evaluation only; deleted after use) | download.pytorch.org | 378 MB | BSD |
| VOiCES reference clip used only as SQUIM-subjective's non-matching reference (never for synthesis) | download.pytorch.org/torchaudio/tutorial-assets | 109 KB | CC-BY-4.0 (VOiCES) |

Total downloaded ≈ 7.8 GB (models 7.04 GB). Disk had 598 GB free. Not downloaded: 1.7B-CustomVoice (4.5 GB; would
exceed the 8 GB budget, and only 2 of its 9 speakers are native English).

### 6.5 How it is wired (`engine/voice/qwen_engine.py`, `qwen_worker.py`, `align.py`)

- Presets with `"engine": "qwen"` and a `persona`. The VoiceDesign model speaks a fixed neutral reference sentence
  in that persona once (cached in `~/VideoStudio/cache/qwen-voices/`); every line is then spoken by the 0.6B Base
  model prompted with that **synthetic** reference ("design then clone", Qwen's documented workflow), so a
  character keeps one voice across lines. Nothing is cloned from a person; no recordings are used as prompts.
- The worker runs in its own venv (`python -I`), offline (`HF_HUB_OFFLINE=1`), loads local model folders only, and
  talks JSON lines over stdin/stdout. Only the line's text, the persona and a seed are sent to it.
- No durations come back: word times come from whisper word timestamps (`align.py`, shared with Phonon; whisper's
  measured early bias of 85 ms / 40 ms is corrected — median word-start error vs Kokoro's own times 50 ms), with the
  proportional fallback; phonemes are spread over each word for visemes. If whisper matches < 85 % of the words
  the line is re-spoken once with another seed. Then the usual pause table, mastering, gating and phrase cuts.
- No speed or pitch control (those keys are dropped from the cache key); pace comes from the persona and pauses.
- Fallback: not installed → the preset's Kokoro `fallback` at plan time; worker error/timeout mid-run → that line is
  rendered with the fallback and flagged in its meta, and the next run retries Qwen. One notice line:
  `Qwen3-TTS voice unavailable (<reason>), using Kokoro`.
- Cache keys include engine, persona, seed, qmode and the design-mode line style.
- Lip-sync QA on a real met-me short (`2026-12-08-met-me-startup-2` re-voiced with `natural-cutscene`):
  lip sync PASS (worst corr 0.64; the Kokoro original 0.68), motion and framing PASS; captions use the aligned
  word times.

### 6.6 Natural presets and measurements (same 4 lines)

Personas are in `presets.py`; voices are text-described (VoiceDesign), so there is no stock-voice list to pick from.

| preset | fallback | F0 med Hz | F0 SD st | jitter c | PESQ | SI-SDR | WER |
|---|---|---|---|---|---|---|---|
| natural-cutscene | cutscene-monologue | 121 | 4.6 | 25 | 4.08 | 28.9 | 0 |
| natural-explainer | explainer-plain | 198 | 5.9 | 23 | 3.79 | 28.3 | 0 |
| natural-guide | explainer-male | 111 | 3.8 | 21 | 4.02 | 28.5 | 0 |
| natural-host (first persona; retuned to ~240 Hz) | duo-host | 276 | 4.9 | 26 | 3.68 | 24.5 | 0.01 |
| natural-finance-bro | finance-bro | 162 | 6.5 | 26 | 4.03 | 29.6 | 0 |
| natural-intern | ps2-intern | 153 | 5.2 | 26 | 4.02 | 29.6 | 0 |
| natural-town-narrator | town-narrator | 103 | 3.1 | 21 | 3.92 | 28.3 | 0 |
| natural-mockumentary | mockumentary | 110 | 4.2 | 26 | 3.91 | 27.6 | 0 |

vs Kokoro presets: jitter 21–26 vs 25–35 cents, predicted SI-SDR +3–5 dB, PESQ equal or higher, prosody movement
in the same range but without the forced flattening. Speed on the M5 Pro: Kokoro 0.13 s per second of audio;
Qwen3-TTS 0.8 s/s uncontended and 1.4–2.3 s/s while another GPU job (a 27B local LLM) ran, plus ~0.4 s/s for the
whisper alignment and a one-off ~10 s per new persona. A 30 s short ≈ 25–60 s of voice synthesis; 20 min of
long-form ≈ 16–45 min.

**Decision:** the measurable gains are artefact proxies, not a naturalness score, and the engine is ~6× slower,
so Kokoro stays the default. The natural presets are options; `prefs.json` `{"defaults": {"voice_natural": true}}`
(toggle on the app's Voices page) or `STUDIO_VOICE_NATURAL=1` makes the shorts styles use them
(`presets.for_style`). Flip it after listening.

### 6.7 Samples (`samples/voice3/`)

`<group>/<line>__<n>-<engine>-<kind>-<preset>.wav`, lines `explain`, `story`, `town`, `metme`; `n`: 1 raw Kokoro stock
voice, 2 current preset, 3 clean/plain variant, 4 Qwen3-TTS natural preset. Groups: `cutscene-monologue` (+
`metme-full__*` with vocal tags), `finance-bro`, `intern`, `explainer`, `town-narrator`, `mockumentary`,
`dialogue-pair`. Videos: `met-me-video__2-kokoro-preset-cutscene-monologue.mp4` vs
`met-me-video__4-qwen3-natural-cutscene.mp4` (same short, only the voice differs).

Re-make the natural samples: `cd engine && ~/VideoStudio/.venv/bin/python -m voice.qwen_engine --samples <dir>
[--only natural-cutscene,natural-intern]`; install check: `python -m voice.qwen_engine --check`.
Re-create the install: `uv venv --python 3.12 ~/VideoStudio/tools/tts-qwen3/.venv && uv pip install --python
~/VideoStudio/tools/tts-qwen3/.venv/bin/python qwen-tts==0.1.1`, then download the two Qwen repos above into
`~/VideoStudio/models/qwen3-tts/<repo name>/` (huggingface_hub `snapshot_download(..., local_dir=...)`).
