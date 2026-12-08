# Voice: diagnosis, research, and what changed (V-VOICE, 2026-12-07)

Code: `engine/voice/` (normalize, lexicon, presets, dsp, kokoro_engine, phonon_engine, render, glue).
Tests: `engine/tests/test_voice.py`. Listening samples: `samples/voice/`.
Every audio number here was measured with scripts. Nobody listened to the output, so anything about how it
*sounds* is unverified (see the last section).

## 1. Diagnosis of the old pipeline (measured)

The old pipeline was Kokoro-82M (kokoro-onnx), synthesising each caption phrase on its own and then joining the clips.

| Problem | Evidence |
|---|---|
| Prosody resets at every caption phrase | Each 3–8-word phrase was synthesised alone (`synth()` ignored `prev`/`nxt`). Kokoro is tuned for 100–200 tokens and degrades below 10–20 (model card). |
| Hard-cut joins, fixed gaps | Trim used a 0.012 amplitude threshold, kept 30 ms, and applied no fades. Gaps were a fixed 0.10 s at commas and 0.24 s at sentence ends, whatever the punctuation. |
| Mispronunciations (espeak front end) | Whisper round trip on the test suite: WER 0.081. "$4.5 million" was read as "dollar four point five million", "O(log n)" as "O login", "12/05/2026" as "12 slash 05 slash 2026". |
| Slow word timing | Vertical formats ran whisper on every phrase, which was 10–18 s of a 17.5 s TTS run. |
| Inaccurate timing in landscape | Estimated word timing in landscape: median error 144 ms, p90 423 ms against ASR. |
| Uneven loudness | Phrase loudness SD was 0.5–2.3 dB. The dialogue range was 5.7 dB. |
| Low-quality upsampling | Upsampling used linear `np.interp`. |
| Vocoder tones | Faint Kokoro vocoder tones at 4.8 and 9.6 kHz, about −90 dB. |

## 2. What changed

- **Whole-line synthesis.** Each line is synthesised in one pass, so prosody flows across caption phrases. The clip is then cut at the silence between phrases.
  - Word and phoneme times come from the model's own **duration output**. This uses the `model-files-v1.1` ONNX export, which outputs durations.
  - Two corrections are applied: a measured 50 ms/speed lag, and a snap that fixes final phones the model "holds" into a pause.
  - Phrase onsets land within a median of 19 ms (max 55 ms) of the audio energy.
- **Pauses by punctuation.** Pauses come from punctuation, scaled by preset and emote:
  - comma 0.16 s, clause 0.24 s, dash 0.22 s, sentence 0.36 s, question 0.40 s, ellipsis 0.55 s.
  - Markup: `[beat]` (0.6 s), `[pause 0.4]`, `*emphasis*` (+2.5 dB plus a 70 ms lead-in).
  - The interiors of pauses are digital zero: 89–98% of pause frames are exactly zero, and the rest are the ≤30 ms fades at the edges.
- **Text normaliser** (`voice/normalize.py`). It handles money, percentages, years, dates, times, ordinals, units, ranges, fractions, versions, big-O notation, URLs, code identifiers and initialisms.
  - Initialisms get stress-correct IPA. Before the fix, "API" was heard as "AAPI".
  - Lexicon precedence: built-in defaults, then `~/VideoStudio/lexicon.json`, then the spec's `"pronounce"`.
- **Mastering** (`voice/dsp.py`, numpy only, about 0.2 s per minute of audio). The chain is:
  - a high-pass filter at 70 Hz, a mud cut and a presence lift;
  - notch filters on the 4.8 and 9.6 kHz vocoder tones;
  - a de-esser, then a compressor whose strength follows `energy`;
  - loudness matching, then a −52 dB expander;
  - a look-ahead limiter at −1 dBFS.
  - Resampling is FFT-based (error 2e-6).
- **Speed:**
  - Synthesis runs on k in-process ONNX sessions on threads. The best setup was 6 sessions × 2 threads, against 10.7 s for 1 session × 12 threads on the same 90 s lecture.
  - There are two cache levels:
    - Phrase clips are keyed by everything that changes the audio.
    - The model's raw output is keyed only by what the model sees.
  - So changing pauses, energy, emphasis, fx or mastering re-runs only the DSP, not the model. Changing scene timing re-runs nothing.

| Measured (other agents were rendering at the same time, load 7–20) | Before | After |
|---|---|---|
| TTS time, 20 s short | 17.5 s | 3.1–3.6 s |
| TTS time, 24 s dialogue | 25.8 s | 5.0 s |
| TTS time, 90 s lecture | 66.3 s | 9.2–11.1 s |
| TTS time, 752 s (12.5 min) narration | n/a | 45 s (real-time factor 0.06; an hour is about 3.6 min) |
| Rerun after changing only `gapSentence` (12.5 min) | full re-synthesis | 0.9 s |
| Suite ASR WER | 0.081 | 0.027 (left: patience→"patients", "log n"→"log in", number formatting) |
| Phrase loudness SD (lecture / dialogue) | 0.46 / 2.29 dB | 0.24 / 1.1 dB |
| Silence-edge steps above −40 dBFS | n/a | 0 (worst −50 dBFS) |
| Lecture word-timing error vs whisper (median / p90) | 144 / 423 ms | 105 / 247 ms (the whisper reference has its own ~50–100 ms jitter) |

## 3. Phoneme export (for lip-sync)

Phonemes are exported in two places:
- `timeline.json` → `scenes[].phrases[].phonemes`: a list of `{p, t0, t1, v}` with times in seconds relative to the phrase start.
- `scenes[].lines[].phonemes`: the same, with scene-local times.

They are written for vertical formats, for dialogue lines, or when the spec has `"phonemes": true`.

Details of the format:
- `p` is a Kokoro/espeak IPA token. Stress marks (ˈ ˌ) are folded into the next phone, and "ː" is merged into the previous one.
- `v` is one of 15 viseme classes: PP FF TH DD kk CH SS nn RR aa E ih oh ou sil. The mapping is `voice/render.VISEME`.
- Times come from the model's durations. They are recomputed after the speed change, pitch resampling, pause edits and trimming, and they are part of the cache key.
- For Phonon, phoneme times are an even split inside whisper-aligned word spans.

## 4. Research: open local TTS (Dec 2026)

Popular "viral" voices such as TikTok's "Jessie" (a real voice actress) and ElevenLabs Adam, Brian, Jessica and Matilda are proprietary cloud voices. They are not available here, and we do not clone or imitate them. Ranking uses the Artificial Analysis open-weights leaderboard, because TTS Arena V2 was unavailable.

| Model | Licence | Quality (AA ELO) | Local fit (M-series, CPU) | Verdict |
|---|---|---|---|---|
| Kokoro-82M (hexgrad) | Apache-2.0 | 1060 | 82M, ONNX, 15–20× real time per session; durations give exact timings | **Default** |
| Phonon 31M (Gradium) | Apache-2.0 (weights and voices) | 1106 | 31M, `ptts`, no torch, ~50× real time on CPU q8_0; 102 stock voices; no timestamps | **Optional second engine** (installed) |
| Ming-3.0-tts-0.5B | MIT | 1179 | 0.5B, MLX port; 14 paralinguistic tags | Worth a trial; not installed |
| Qwen3-TTS 1.7B CustomVoice | Apache-2.0 | n/a | MLX 8-bit; preset speakers plus instruction-driven style | Candidate for emotive lines; heavier |
| ZONOS3-Mini, Kyutai TTS 1.6B (CC-BY), Pocket TTS, Soprano 80M, KittenTTS | Apache / CC-BY / MIT | lower or n/a | small | Possible, not better than Kokoro on evidence |
| Maya1 3.3B | Apache-2.0 | 1049 | 3.3B, slow on CPU | No: not better than Kokoro |
| Chatterbox | MIT, adds a Perth watermark | 1023 | torch | No: retired, watermarked, clone-first |
| Fish Drama 3 | Fish community licence (conditional) | 1280 | 35B MoE, clone-only | No: licence, size, cloning |
| Breeze TTS 2, Fish S2 Pro, Voxtral 4B TTS (CC-BY-NC), F5-TTS (CC-BY-NC), Spark-TTS (CC-BY-NC-SA), XTTS-v2 (CPML) | **non-commercial** | — | — | **Unusable (non-commercial)** |
| IndexTTS (needs an agreement), VibeVoice (pulled or risky) | restricted | — | — | Unusable |

Kokoro faster-runtime notes:
- kokoro-coreml and FluidAudio (ANE, Swift) claim 57–85× real time, but neither exports durations in our path.
- The CoreML execution provider in onnxruntime measured slower here: 11.6 s against 6.1 s.

Sources:
- Leaderboards and Kokoro: https://artificialanalysis.ai/text-to-speech/leaderboard/open-weights · https://huggingface.co/spaces/TTS-AGI/TTS-Arena-V2 · https://huggingface.co/hexgrad/Kokoro-82M (VOICES.md grades) · https://github.com/thewh1teagle/kokoro-onnx
- Phonon: https://huggingface.co/gradium/phonon-31m-en · https://huggingface.co/gradium/phonon-voices · https://pypi.org/project/ptts/
- Other open models: https://huggingface.co/inclusionAI/Ming-3.0-tts-0.5B · https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice · https://huggingface.co/Zyphra/ZONOS3-Mini · https://huggingface.co/kyutai/tts-1.6b-en_fr · https://github.com/kyutai-labs/pocket-tts · https://huggingface.co/ekwek/Soprano-1.1-80M · https://github.com/KittenML/KittenTTS · https://huggingface.co/maya-research/maya1 · https://github.com/resemble-ai/chatterbox
- Licences and restricted models: https://huggingface.co/fishaudio/Drama-3/blob/main/LICENSE · https://huggingface.co/fishaudio/s2-pro/blob/main/LICENSE.md · https://www.mindstudio.ai/blog/breeze-tts-2-license-commercial-use · https://huggingface.co/mistralai/Voxtral-4B-TTS-2603 · https://huggingface.co/SWivid/F5-TTS · https://huggingface.co/SparkAudio/Spark-TTS-0.5B · https://github.com/index-tts/index-tts · https://github.com/microsoft/VibeVoice
- Faster Kokoro runtimes: https://huggingface.co/mattmireles/kokoro-coreml · https://github.com/FluidInference/FluidAudio
- Popular proprietary voices: https://elevenlabs.io/docs/help-center/product/voices/voice-library/what-voices-are-popular-on-tik-tok-you-tube-and-social-media · https://goodmorningamerica.com/gma/story/meet-woman-tiktoks-famous-jessie-voice-92990300

Phonon vs Kokoro on the same 20 s script:
- Both scored WER 0.
- Phonon took 4.7–5.2 s against Kokoro's 3.1–3.6 s. Phonon's time is mostly whisper alignment, because it reports no durations.
- Phonon's spectrogram shows no vocoder tones. It has no rate control.
- Kokoro stays the default because of its exact durations (which matter for captions and lip-sync), its speed, and the fact that it is already installed. Phonon is offered for voice variety. Which one sounds better needs a human to listen.

## 5. Downloads and installs (all from official sources)

| What | URL / source | Size | sha256 | Licence |
|---|---|---|---|---|
| Kokoro v1.0 ONNX with a duration output, saved as `~/VideoStudio/models/kokoro-v1.0.timed.onnx` | https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/kokoro-v1.0.onnx | 325,505,369 B | beb0d1848dee9a49da392cc3df26958d46cfa35d321edf434f52949153f0df3a | Apache-2.0 |
| voices-v1.0.bin (same release; identical to the installed file, copy kept in `~/VideoStudio/dl/kokoro-v1.1/`) | …/model-files-v1.1/voices-v1.0.bin | 28,214,398 B | bca610b8…7fbf7d (same as v1.0) | Apache-2.0 |
| Phonon 31M en, `model.q8.gguf` | hf gradium/phonon-31m-en @92741c5b07d085ff840e26fea8ce43110b87852f | 64,512,352 B | a7d9aad2cd6dc66473f24a08bc6d2939030ef4d751ef82349361fbef3272dbae | Apache-2.0 |
| Phonon 31M en, `model.safetensors` | same | 102,823,920 B | 8a04cf833cfe69b67c2ec968b2d31244655b9accc84ade9c0ebcc176f2074607 | Apache-2.0 |
| Phonon `default-voice.safetensors`, config, tokenizer | same | 256 KB + 0.3 MB | dc537478eaadc1a5257fcda2e3501ab81e14c111a5d95a5838f350db2afd0f1a (voice) | Apache-2.0 |
| Phonon voice catalog (102 voices, `voices.jsonl`) | hf gradium/phonon-voices @da6c9ec0d47be8df5c87c730a3aa97187f3229c3 | ~0.8 MB | pinned by revision | Apache-2.0 |
| Python package `ptts==0.8.1` (venv only, via uv) | https://pypi.org/project/ptts/ | wheel | — | MIT / Apache-2.0 |

Notes:
- The total is about 0.5 GB.
- Phonon files live in `~/VideoStudio/models/hf`, which is an explicit `cache_dir`. Only the five files the q8_0 CPU path reads are fetched.
- `ptts` is listed in `requirements.in` as a commented optional extra. `requirements.lock` is unchanged.

## 6. Presets (`voice/presets.py`; `presets.describe()` lists them with grades)

| Preset | Voice | Notes |
|---|---|---|
| narrator-warm | af_heart (A) | |
| narrator-warm-male | am_michael:0.6+am_fenrir:0.4 blend | pitch −0.5 |
| narrator-energetic / -male | af_bella (A−) at 1.12 / am_puck+am_michael blend | |
| explainer / explainer-male / explainer-british | af_heart / male blend / bf_emma | |
| lecture / lecture-male | | slower, longer pauses, light compression |
| deadpan | am_michael | 0.94×, −1 st, pause ×1.4 |
| hype | am_puck | 1.18×, +0.5 st |
| villain | am_fenrir | 0.9×, −3 st |
| kid-safe-cartoon | af_bella | +3.5 st |
| robot-sidekick | am_puck | ring-mod and comb fx |
| duo-host / duo-sidekick, duo-male / duo-female | | dialogue pairs |
| phonon-narrator / -explainer / -energetic / -hype / -villain / -kid / -duo-host / -duo-sidekick | Phonon stock voices Miles, Harper, Easton, Russell, catalog characters | Phonon engine |

How to use them:
- A preset can go anywhere a voice can: the spec `voice`, `cast` entries, or a line's `voice`. Explicit keys override the preset.
- Per-line `emote` or `style` adjusts the voice. The options are neutral, happy, laugh, excited, shocked, angry, sad, thinking, confused, skeptical, smug, deadpan, whisper and punchline. Punchline adds a 0.45 s beat before the line.
