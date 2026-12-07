# Performance research: making the studio faster without losing quality

Stream: PERFORMANCE RESEARCH. Date: 2026-12-07. Machine: Apple M5 Pro (6 + 12 CPU cores reported by `sysctl hw.perflevel0/1`), 48 GB, macOS, Ollama 0.40.21 (MLX runner), kokoro-onnx 0.6.1, onnxruntime 1.32, manim 0.22.1, Playwright 1.65, ffmpeg 9.1.

This plan comes from reading the code (`engine/studio.py`, `engine/prebuild.py`, `engine/ext/manim_clip.py`, `engine/ext/ingest.py`, `engine/director/*`, `engine/app/*`), the Ollama server log (`/opt/homebrew/var/log/ollama.log`), the timings of the local runs already on disk, a few small measurements, and current upstream projects. Other agents were using the machine while I measured (another local director run was talking to Ollama at the same time), so every absolute number below is a lower bound or "order of magnitude". Ratios measured side by side are more reliable. The benchmark protocol at the end is how to get clean numbers.

---

## 1. Executive summary

**Where the time goes now.** On a local run, almost all the wall time is LLM time, and much of it is waste rather than useful generation. In the 47-second short (`2026-12-07-why-binary-search-is-o-log-n`, 1,515 s total), `visuals` took 1,151 s to produce eight visual objects of 46 to 358 characters each. The Ollama log shows **no request completing for about 11 minutes (16:32:45 to 16:44:10)**. In that window the director tried to switch to the fast model `qwen3.5:9b` ("did not answer in time"). An earlier attempt to load that model saw only 4.9 GiB of system memory free. A large `anyOf` batch schema was also being decoded at about 1 token per 7 seconds. The engine side of the same video (TTS, preview, render, mix, QA) took about 52 s.

For long videos the engine side matters more:

- Mix/loudnorm: about 2 min per hour of video, of which about 60% is the loudnorm filter itself (measured).
- Music synthesis: about 60 s per hour, single-threaded (measured).
- TTS: about 3.5 min per hour at about 17x realtime.
- Word alignment: about 15 min per hour if whisper is on.
- Render capture: estimated 3 to 6 min per hour.

**Top 10 actions**, ranked by (time saved × confidence) ÷ effort. S = under half a day, M = 1 to 2 days, L = more than 3 days.

| # | Action | Stage / owner | Expected gain | Confidence | Quality risk | Effort |
|---|---|---|---|---|---|---|
| 1 | **Stop the LLM from stalling.** Use one model per phase: never interleave the 27B and 9B on one GPU. Pin one `num_ctx` for a whole run, because changing it restarts the MLX runner (seen 17:14:17). Replace the fixed wall-clock deadline with a no-progress watchdog (abort if no token for N s). Probe the runner's real slot count instead of hard-coding 2. | LOCAL `director/llm.py`, `pipeline.py` | Removes 10–15 min from the 25-min short; avoids timeouts and retries everywhere | High (seen in the logs) | None | S |
| 2 | **Replace the big `anyOf` visual-batch schema** with a flat schema (`visuals: [{n, type, fields…}]`, one loose object) or one small call per type. Validate with the existing Python checks. The log shows the xgrammar matcher plus speculative drafting ran at about 0.13 iterations/s on that request, while simple schemas ran at 90%+ draft acceptance. | LOCAL `pipeline.do_visuals` | Several minutes per video; batch calls stop failing and falling back to per-scene calls | Medium-high | None (same validators) | S |
| 3 | **Lay prompts out for the prefix cache.** Ollama's MLX prefix cache only reused 315–362 tokens (the system message) out of 1.4k–3.5k-token prompts, even when `matched` was about 2,000. Fresh prefill measured about 144 tok/s, so each call spent 10–25 s re-reading the same notes, catalog and source. Put everything stable for a stage (grounding, prefs/notes, type notes, catalog excerpt, the chapter's source excerpt) in the **system message** or a fixed first user turn, and put only the varying part last. | LOCAL prompts / `ask()` | 30–60% of prefill time, which is most of the time per call | Medium (cache granularity on hybrid-attention models needs one confirming test) | None | S–M |
| 4 | **Mix with measured linear gain instead of single-pass `loudnorm`.** Run the filter chain once to a temp file, measure with `ebur128=peak=true` (2.4 s for 13 min), then apply `volume` + `alimiter` (0.3 s) and AAC. Single-pass `loudnorm` is dynamic mode, which rides gain and can pump the music bed. It also oversamples to 192 kHz: 16.8 s of the 27.7 s mix of a 13.2-min file. Reuse the measurement in QA. | CORE `cmd_mix`, `cmd_qa` | Mix about 3x faster (about 2 min → about 40 s per hour); one fewer full audio decode in QA | High (measured) | **Better** (no gain riding; loudness exact) | S |
| 5 | **Word timings straight from Kokoro.** Install the `model-files-v1.1` export of `kokoro-v1.0.onnx`. It is the same model re-exported with a `duration` output, and kokoro-onnx 0.6.x uses it in `create_timed()`. Call `create_timed()` and drop mlx-whisper alignment. The model now installed has one output (`audio`), so `has_timings` is False today. | CORE `TTS.synth`, `align_words` | Removes whisper's cost (about 4x realtime, about 15 min per hour); gives exact word captions to long-form for free | Medium-high (check audio is identical) | None if audio matches; timings exact rather than recognised | M |
| 6 | **Fix colour tagging and banding.** The final file is `yuvj420p`, `color_range=pc`, `color_space=bt470bg`: full-range BT.601 from the MJPEG pipe. Convert explicitly to limited-range BT.709 (`-vf scale=out_color_matrix=bt709:out_range=tv -colorspace bt709 -color_primaries bt709 -color_trc bt709`). Add `-x264-params aq-mode=3` against banding on flat dark themes, as HyperFrames does. | CORE `encoder_cfg` | 0 s (quality fix, slight bitrate change) | High | **Better** (correct colours on YouTube; less banding) | S |
| 7 | **Run memory-aware stages in sequence.** In local mode, unload the LLM (`keep_alive: 0`) once directing is done, before TTS, Manim and render. The 27B uses about 28 GB at 16k context with parallel=4. Size TTS and render workers from free memory, not total memory. Don't let the app start a render while a director job holds the model. | LOCAL `auto.py`, CORE `default_workers`, APP job queue | Prevents swap storms like the 4.9 GiB-free load at 16:07; render workers get the memory | High | None | S |
| 8 | **Parallelise music synthesis and cut its cache.** Sections are independent: synthesise them in a process pool. Store the per-section cache as FLAC/Opus, or drop it, since resynthesis runs at 60x realtime. The `.npy` cache is about 640 MB per hour (139 MB measured for 13 min). | CORE `cmd_music` | About 60 s → under 10 s per hour; about 0.6 GB disk per hour | High | None | S |
| 9 | **Align render units to scenes** (unit = scene, or a 10-s slice inside a scene). Key each unit on scene-local content plus its offset within the scene, not on absolute page frames. Today an edit that shifts timing early in a chapter re-renders every later unit of that chapter. | CORE `cmd_build` / `_unit_keys` | On edit-and-rerender loops (the feedback workflow), re-render only changed scenes: often 5–20x less render work | Medium | None | M |
| 10 | **Pipeline the local director with the engine.** Each chapter's TTS (CPU) and Manim prebuild (CPU) can run as soon as that chapter's script and visuals exist, while the LLM (GPU) writes the next chapter. Chapters are already independent units in both systems. | LOCAL `pipeline.py` + CORE (per-chapter `tts`) | Hides TTS and Manim time (minutes for an hour lecture) behind LLM time | Medium | None | M |

**Worth testing next, not yet ranked** (big potential, unproven here):

- (a) `qwen3.5:35b-a3b-nvfp4` (MoE, 22 GB) as the model for the extraction and visual phases. A community benchmark shows the 30B-A3B class with about 7x faster prefill and about 4x faster decode than a dense 27B. A quality A/B is required.
- (b) mlx-lm against Ollama for prefill on this M5 Pro. 144 tok/s looks low against Apple's published M5 TTFT numbers. NVFP4 may not use the M5 GPU neural accelerators; measure an `mxfp4`/affine 4-bit build.
- (c) HTML-in-Canvas `drawElementImage` capture. HyperFrames reports 1.6x faster capture than `Page.captureScreenshot` on a macOS GPU.

---

## 2. Per-stage analysis

### 2.1 LLM director (local: Ollama + qwen3.8:27b, qwen3.5:9b)

**What the code does.** `director/pipeline.py` runs these stages: pack, brief, digest, plan, outline, script, verify, visuals, spec, tts, balance, preview, make. Each is cached by a hash of its inputs, and each LLM answer is cached by (model, prompt, schema). Calls go through `OllamaBackend._chat` with `stream`, `keep_alive: "30m"`, `format: <JSON schema>`, `think: false`, and `num_ctx = ctx_for(need)`, which picks 8k, 16k, 32k or 64k per request. A per-request deadline is `first_byte + (max_tokens+200)/8` s. A `ThreadPoolExecutor(2)` fans out chapter jobs. Fast-role calls go to a second model (`qwen3.5:9b`) when configured, after a `healthy()` probe.

**Evidence of where the time goes.**

- Stage times, short (`2026-12-07-why-binary-search-is-o-log-n/director/timings.json`): brief 13, digest 35, plan 22, outline 118, script 83, verify 40, **visuals 1151**, tts 36, make 12; total 1,515 s. 15 LLM calls, 1,462 s of LLM time.
- The same short with 49 calls (`2026-12-07-test-local-binsearch`): **script 1293**, visuals 653, digest 251; total 2,388 s, 10 retries.
- Ollama log, 16:32:45 to 16:44:10: no completions. One request finished prefill at 16:33:23 and returned at 16:44:10 after **86 decode iterations** (about 815 drafted tokens). Requests ending "2m0s" / "1m0s" in the GIN log are the client deadlines firing. The director log says "fast model qwen3.5:9b did not answer in time". At 16:07:51 the scheduler logged `system memory free="4.9 GiB"` with 19.6 GiB of GPU budget available. So the GPU and memory were shared with a second model load and with other processes.
- The MLX runner restarts when `num_ctx` changes: "stopping mlx runner subprocess" at 17:14:17, then a reload at 16384. Loading takes about 3–12 s, and the prefix cache is lost.
- MLX auto-parallelism varies by headroom at load time: `parallel=2` at 16:05 (8k context, less free memory), `parallel=4` at 17:14 (16k). The director hard-codes 2.
- Prefix cache: `prefix_cache.go` lines show `matched=2013 cached=362`, `matched=2128 cached=315` and similar. Long shared prefixes match, but only about 315–400 tokens are stored as reusable. This looks consistent with a hybrid linear-attention model (Qwen3.5/3.8 use recurrent DeltaNet layers, whose state can only be checkpointed, not truncated) checkpointing at message boundaries. My conclusion from the log; not documented upstream.
- Quick measurements (shared machine; another director run was active): decode **15–16 tok/s** with or without a JSON schema (100 output tokens); fresh prefill **144 tok/s** on a 4,021-token prompt (28.9 s); identical repeat 0.07 s. MTP speculative decoding is already on (`speculate_stats` shows 0.5–1.0 acceptance; JSON gets about 0.9–1.0). `think:false` is respected (0 thinking characters).

**Conclusions.** Two things dominate: stalls and retries (scheduling), and prefill (prompt layout). Raw decode speed comes after both. A 25-minute short should be 3–5 minutes on this machine with the same model.

**Options.**

1. *Scheduling hygiene* (top-10 #1, #2). One model at a time (the code already defaults to one, but the app passed `fast=qwen3.5:9b`). Use a constant `num_ctx` per run, chosen once from the largest expected prompt; 32k at parallel 2–4 fits easily. Replace the deadline with a progress watchdog: the client already streams, so abort if no chunk arrives for about 60 s after prefill. Read slots from a startup probe: send N tiny concurrent requests and see whether they overlap. Don't hard-code 2. Avoid `anyOf` mega-schemas; constrained decoding cost grows with grammar complexity, and the MTP drafts must be grammar-checked too.
2. *Prefix-friendly prompts* (#3). Make the system message per stage the stable "long context", and keep the volatile part short and last. For per-chapter fan-out, put the chapter's shared source excerpt before the per-scene list. Pre-warm: send the stable prefix once with `num_predict: 1` before fanning out.
3. *Fewer, larger calls.* `visuals` already batches 6 scenes per call. Raise it to a whole chapter once the schema is flat. `verify` can share the `script` prefix so its prefill is almost free. Use the cache key from `ask_json` to skip re-asking after a crash; this already works.
4. *Phase-ordered model routing.* Run the strong-model stages (brief, plan, outline, script, verify) first, then unload it and load a faster model for visuals, layout fixes and preview fixes. One swap costs about 10 s, against minutes of interleaving. Candidate fast model: `qwen3.5:35b-a3b-nvfp4` (MoE, 22 GB, MLX). On an M1 Ultra the Qwen3-30B-A3B MoE prefilled 4k tokens in 2.9 s against 19.6 s for dense Qwen3.8-27B, and decoded at 80 against 22 tok/s on Ollama. Quality must be A/B tested on visuals and checks before switching. `qwen3.5:9b-mtp-nvfp4` (7.6 GB) is the smaller choice.
5. *Engine choice.* Ollama 0.40 already uses MLX with MTP drafting, a prefix cache and an MLX request scheduler. mlx-lm alone has **no prefix cache** (identical-prompt repeats cost a full prefill in the benchmark) and was slower on prefill at short prompts. Keep Ollama.

   Do test `qwen3.8:27b-dflash2-nvfp4`, published in the Ollama library 5 days ago. DFlash2 drafting reported +57% decode on an M3 Pro for fresh generation, with no gain when prefill-bound.

   Also test an `mxfp4`/affine 4-bit 27B under mlx-lm against Ollama's `nvfp4` for prefill speed. Apple's M5 MLX numbers (14B dense, 4k prompt, under 10 s TTFT on the base M5) suggest an M5 Pro should prefill a 27B well above 144 tok/s, if the kernels use the GPU neural accelerators.
6. *Thinking.* Keep `think:false` for every JSON step (already done). If quality ever needs reasoning, use `think:"low"` only for plan and verify; the model advertises levels `false, low, medium, xhigh`.
7. *Quantization at 48 GB.* nvfp4 27B (18 GB on disk, 28 GB resident at 16k × 4 slots) is the right class. `mxfp8` (30 GB) would leave too little room for render workers. Lower the slot count rather than going to a smaller quant if memory is tight.

**Sources:**

- Ollama MLX blog: https://ollama.com/blog/mlx-apple-silicon (2026-03)
- Benchmark gist, Ollama vs mlx-lm vs Rapid-MLX, Qwen3.8-27B and Qwen3-30B-A3B on M1 Ultra, run 2026-09-02: https://gist.github.com/zachrattner/1505d0387046a18f0ba9297e9ddf702e
- Tag lists, checked 2026-12-07: https://ollama.com/library/qwen3.8/tags and https://ollama.com/library/qwen3.5/tags
- DFlash2 on MLX: https://huggingface.co/cfontes/qwen3.8-27b-mlx-dflash2
- DFlash paper: https://arxiv.org/pdf/2602.06036
- Apple M5 MLX: https://machinelearning.apple.com/research/exploring-llms-mlx-m5
- MLX parallelism background: https://www.popularai.org/p/ollama-num-parallel-mac-mlx

Licenses: Ollama MIT, mlx-lm MIT, Qwen3.x weights Apache-2.0 (per `ollama show`).

### 2.2 TTS (Kokoro via kokoro-onnx)

**What the code does.** `tts_plan` splits narration into phrases (sentences; long ones split at `,;:` into 5–16-word pieces). Each phrase is cached as a WAV keyed by (voice settings, text). Missing phrases go through a spawn-context `multiprocessing.Pool` of `min(9, ncpu//2)` processes, each with a 2-thread ONNX Runtime CPU session of the fp32 325 MB model. Each phrase is one `Kokoro.create()` call. The `prev`/`next` context is used only by ElevenLabs. `voice.wav` is streamed with constant memory. Word timing is estimated from word lengths, or (vertical shorts) aligned by **mlx-whisper large-v3-turbo per phrase, sequentially**.

**Measurements** (one 7.3-s phrase, shared machine):

| Configuration | Synthesis time | Speed |
|---|---|---|
| CPU EP, 2 threads | 2.93 s | 2.5x realtime per process |
| CPU EP, 6 threads | 1.15 s | 6.4x realtime |
| CoreML EP (kokoro-onnx) | 2.63 s | 2.8x realtime |

The CoreML EP compiles for 2.6 s and gains almost nothing, because of dynamic shapes. Nine processes × 2.5x gives about the observed 17–22x aggregate. The short's `tts` stage took 36 s for 48 s of audio: pool spawn and imports per process, the whisper model load (`import mlx_whisper` alone is 1.5 s), and 20 sequential whisper calls dominate a job this small.

**Options.**

1. *Kokoro durations instead of whisper* (#5). kokoro-onnx 0.6.x has `create_timed()`. It returns per-phoneme timings when the model has a `duration` output, and the `model-files-v1.1` release re-exported every model with that output.
   - Map phoneme groups (espeak inserts spaces between words) to display words with the same `difflib` matcher already used for whisper.
   - Check audio identity: synthesise 50 phrases with the old and new files and require correlation ≥ 0.999 and equal length. The release notes quote spectral correlation against fp32 of 0.999 for fp16 and 0.916 for int8, so **use the fp32 file**.
   - This removes the whisper pass, and with it the mlx-whisper import and GPU use during TTS. That also matters for item 7: no GPU contention with a loaded LLM.
2. *Fewer, longer synth calls.* Synthesise a whole sentence (or scene) per call and cut it into phrases at the returned word timings. That gives fewer calls, better prosody across commas, and the same cache key per phrase via a second-level map. Medium effort; it changes the cache layout, so do it only together with #1.
3. *Pool sizing.* Measured: 6 threads gives 6.4x and 2 threads 2.5x. Throughput per core is similar, so the current 9×2 layout is fine on an idle machine. On a busy one (LLM generating), use 4×2 and leave the efficiency cores to the OS. Start the pool once per `studio auto` run, not per chapter, if #10 lands.
4. *ANE / Core ML ports.* Native Core ML conversions claim 31–79x realtime on Apple Silicon, using the Neural Engine and leaving CPU and GPU free (`mattmireles/kokoro-coreml`, FluidAudio). They are different exports: voice quality must be checked by listening and by the same correlation test. They also need a Swift or coremltools runtime. Worth it later for overlapping TTS with the LLM; not first. mlx-audio's Kokoro (MIT) gives no word timestamps for Kokoro and no published speed advantage, so skip it.

**Sources:**

- kokoro-onnx releases (model-files-v1.1 with duration output, 2025-03-01): https://github.com/thewh1teagle/kokoro-onnx/releases (MIT)
- onnx-community variants: https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX (Apache-2.0)
- Timestamped export: https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX-timestamped
- Core ML port: https://huggingface.co/mattmireles/kokoro-coreml
- FluidAudio: https://github.com/FluidInference/FluidAudio (Apache-2.0)
- mlx-audio: https://github.com/Blaizzy/mlx-audio (MIT)
- ONNX Runtime CoreML EP: https://onnxruntime.ai/docs/execution-providers/CoreML-ExecutionProvider.html

### 2.3 Build and prebuild

`cmd_build` inlines `runtime.js` (466 KB) and `themes.css` (446 KB) into every page HTML, which is about 1 MB per chapter page. It writes them only when changed and hashes unit keys. That is cheap: seconds even for an hour.

`prebuild` renders Manim clips in a thread pool (≤ 6) and hard-links frames into `render/assets`, which is good.

**Problem:** asset digests re-hash files keyed by (path, size, mtime) in process memory only, so each `studio` subprocess re-hashes every page image and clip directory. For an hour lecture with hundreds of page images that is about 1 s. Not worth changing.

### 2.4 Frame rendering (Chrome via CDP, then ffmpeg)

**What the code does.**

- `default_workers()` is `min(ncpu//2, 10)` with GPU compositing (9 here), capped at 1.2 GB per worker.
- Each worker keeps one Chrome open and reuses one page per chapter.
- For each unit of about 10 s, the worker gets a static mask from `window.__staticUntil`. For each frame that is not static it runs `window.seek(t)` (awaited promise), then `Page.captureScreenshot` with `jpeg`, `quality: 92`, `optimizeForSpeed`.
- The bytes are piped to `ffmpeg -f image2pipe -c:v mjpeg` and encoded with `libx264 -preset veryfast -crf 18 -threads 4`.
- Units are concatenated with `-c copy -movflags +faststart`.
- The final mix copies the video stream again with `+faststart`.

**Measurements** (one worker, gallery page, frames at t = 40 s, shared machine):

| Capture setting | Speed | Average frame size |
|---|---|---|
| JPEG q92 | 118 fps | 40 KB |
| JPEG q80 | 126 fps | 32 KB |
| PNG, `optimizeForSpeed` | 94 fps | 70 KB |
| PNG, normal | 63 fps | 40 KB |
| WebP q92 | 36 fps | 19 KB |

Seek costs about 0.4 ms. So per frame the cost is the screenshot: GPU readback, then encode and base64. With 9 workers the GPU compositor and CPU are shared, which fits the "8 workers best" note in the code.

The 48-s short rendered in 6 s (1,429 frames, about 240 fps including startup). For an hour (108k frames) at 300–600 effective fps, render is 3–6 min. The static mask cuts captures further on slide-like content.

**Encoder** (30 s of a 1080p gallery render, re-encoded from an FFV1 reference):

| Encoder | Wall time | CPU time | Size | SSIM | PSNR |
|---|---|---|---|---|---|
| x264 veryfast crf18 t4 | 1.45 s | 8.3 s | 0.62 MB | 0.99958 | 50.0 dB |
| x264 medium crf18 | 1.84 s | 10.0 s | 0.69 MB | 0.99969 | 50.5 dB |
| h264_videotoolbox q72 | 3.3 s | 3.4 s | 2.37 MB | 0.99957 | 50.2 dB |
| hevc_videotoolbox q65 | 3.5 s | 3.5 s | 1.74 MB | 0.99934 | 49.3 dB |

The VideoToolbox wall times include decoding the FFV1 reference. x264 at about 600 fps on 4 threads is far faster than capture, so **the encoder is not the bottleneck**. VideoToolbox uses less CPU but gives 3–4x larger files at equal SSIM. Keep x264 for final output; VideoToolbox is fine for quick drafts only.

**What others do** (checked 2026-12-07):

- **Remotion** (v4.0.534+): parallel encoding, meaning frames stream into ffmpeg while capture continues. We already do this per unit. Remotion also has *shared-memory capture* on Apple Silicon macOS 15+, which hands raw bitmaps to ffmpeg with no JPEG or PNG step. It needs a **patched Chromium build** (157.0.8080.0 plus `remotion-shared-memory-v3.patch`). JPEG is faster than PNG for regular screenshots; the default concurrency is half the threads, and they recommend `npx remotion benchmark`. License: Remotion's own company license (NOASSERTION on GitHub). **Do not copy code**; the idea is free to use.
- **HyperFrames** (heygen-com/hyperframes, Apache-2.0, 97k stars, active today) is the closest design to ours: seekable HTML in headless Chrome, then ffmpeg.
  - Capture modes: BeginFrame (Linux headless-shell only), screenshot, and **drawElement**. drawElement uses the HTML-in-Canvas API `canvas.drawElementImage()` behind `--enable-features=CanvasDrawElement`. Their code comment: "~46% faster than Page.captureScreenshot on local GPU … macOS 1.6×", with pixel-perfect output on a GPU.
  - Optional in-page WebCodecs H.264 encode, single worker only.
  - Static-frame dedupe with verification samples.
  - JPEG q80 default, about 2.5 cores per worker.
  - x264 `-bf 0`, `aq-mode=3:aq-strength=0.8:deblock=1,1`, explicit bt709 tagging.
  - Thread count is pinned, because x264 output depends on the thread count.
- **`HeadlessExperimental.beginFrame`** works only with chrome-headless-shell on Linux, so it does not apply to us on macOS.
- **HTML-in-Canvas** status: Chrome origin trial (Chrome 148 onward, extended through 160). The attribute was renamed `layoutsubtree` → `content="drawable"` in 155. Usable locally via the feature flag. The API is still changing, so it is a risk.

**Options for our DOM runtime, in order.**

1. Correct colour pipeline and banding (#6). The output today is full-range BT.601. Also add `-bf 0` only if a player issue shows up (not needed for YouTube).
2. *Lossless-ish capture for quality.* PNG with `optimizeForSpeed` costs about 20% of capture speed and removes one lossy generation (JPEG 4:2:0 at q92 before x264). The ffmpeg PNG decode cost per worker must be measured: decoding uses CPU that x264 also needs. Adopt only if the benchmark shows ≥ 0.5 dB PSNR gain on text-heavy frames for ≤ 15% total render time.
3. *Overlap within a worker.* Today seek, capture and pipe write are serial in one Python thread. Starting the next `seek` while the previous screenshot's bytes are written (CDP calls are sequential, but the pipe write and base64 decode can move to a writer thread) gives maybe 5–15%. Small effort.
4. *drawElement capture* (HyperFrames-style). Expected about 1.3–1.6x capture throughput on the GPU, but it needs the runtime wrapped in a `<canvas>` with a drawable subtree, and fallbacks. Effort L, and an experimental API. Revisit once it ships unflagged.
5. *Scene-aligned units* (#9) for re-render work. Also drop `+faststart` on the intermediate `render/video.mp4`, since mix writes the final file with faststart anyway. That saves one full rewrite of the video per render, a few seconds per hour.
6. Do **not** raise the worker count above the measured best. Re-measure the best count while the LLM is unloaded (#7).

**3D (three.js).** WebGL scenes are not static, so every frame is captured. They need `preserveDrawingBuffer` or a post-seek `gl.finish()`-style wait for screenshot correctness. The runtime's async seek covers loading; check frame-exact output in the benchmark.

**Sources** (all checked 2026-12-07):

- Remotion: https://www.remotion.dev/docs/shared-memory-capture, https://www.remotion.dev/docs/parallel-encoding, https://www.remotion.dev/docs/performance
- HyperFrames: https://github.com/heygen-com/hyperframes (`packages/engine/src/services/drawElementService.ts`, `config.ts`, `streamingEncoder.ts`, `inPageEncodeEligibility.ts`, `beginFramePlatform.ts`)
- HTML-in-Canvas: https://developer.chrome.com/blog/html-in-canvas-origin-trial and https://developer.chrome.com/blog/html-in-canvas-ot-changes
- HeadlessExperimental: https://chromium.googlesource.com/devtools/devtools-frontend.git/+/HEAD/node_modules/devtools-protocol/pdl/domains/HeadlessExperimental.pdl
- Revideo (MIT) and Motion Canvas (MIT) draw to a `<canvas>` and can encode in-page. That only suits canvas-native content, so it is not a fit for a DOM runtime.

### 2.5 Manim clips

**What the code does.** It renders each clip with `manim render … --format mp4 --disable_caching` (Cairo) at the scene's exact narration duration. Then ffmpeg extracts JPEG frames at `-q:v 3` and holds the last frame. The cache key includes `duration:.2f`. The browser shows the frames as `<img>` and they are captured again as JPEG, then x264.

Measured from `meta.json` files: 1080p clips of 3.6–15.9 s render in 3.3–8.9 s, that is 1–4x realtime, with up to 6 in parallel. Manim 0.22.1 already includes the Cairo 2.2x speedup from 0.21.

**Options.**

1. *Cache robustness.* Any narration re-time changes `duration` and forces a full Manim re-render. Two choices: key on the animation code plus cue times rounded to frames, and render at natural length then hold or trim (the template paces itself from `DURATION`, so that only works for code that doesn't read DURATION); or bucket durations (round up to 0.5 s, then trim). Gain: whole re-renders avoided on edit loops. Effort S.
2. *Quality.* Use `--format png` (png-sequence), or extract at `-q:v 2`. That removes one lossy generation: mp4, then JPEG q3, then JPEG q92, then x264. Disk cost is roughly 2–4x on cached frames, so use a high-quality JPEG (q2) or WebP if disk matters. Measure SSIM on line-art edges.
3. LaTeX: templates should avoid `MathTex` where `Text` will do. Manim's own tex cache (`media/Tex`) is thrown away because each clip runs in a fresh directory with `--media_dir media`. A shared `--media_dir` for the Tex subfolder only (e.g. `<project>/cache/manim/_tex`) keeps compiled SVGs across clips. Gain: about 1 s per formula on cold builds.
4. OpenGL renderer: became file-writing by default in 0.22, but it differs in output from Cairo (anti-aliasing, stroke width). Not worth the visual-regression risk for clips that already render in about 1x realtime.

**Sources:**

- Manim 0.21 changelog (Cairo 2.2x): https://docs.manim.community/en/stable/changelog/0.21.0-changelog.html
- Manim 0.22 release: https://newreleases.io/project/pypi/manim/release/0.22.0
- License: MIT

### 2.6 Music

`cmd_music` synthesises sections of about 75 s sequentially (measured **1.29 s per 78-s section**, so about 60 s per hour). It caches each section as int16 stereo `.npy` (139 MB for 13 min, about 640 MB per hour) and streams FLAC through ffmpeg.

**Options:** a process pool over sections, with the crossfade done when sections are joined; store the cache as FLAC or drop it (#8).

### 2.7 Mix, loudness, QA

**What the code does.** `cmd_mix` runs one ffmpeg command: highpass, compressor, sidechain-ducked music, `amix`, then **single-pass `loudnorm=I=-14:TP=-1.5:LRA=11`**, AAC 192k, video `-c copy`, chapters and `+faststart`. QA then decodes the whole audio again (`ebur128` + `silencedetect`) and grabs frames with separate ffmpeg processes.

**Measured on a 13.2-min project:**

| Step | Time |
|---|---|
| Full current mix (audio part) | 27.7 s |
| Filter chain alone | 1.4 s |
| `loudnorm` alone | 16.8 s |
| `ebur128` measure | 2.4 s |
| `volume` + `alimiter` | 0.3 s |
| AAC (`aac`) | 5.4 s |
| AAC (`aac_at`, AudioToolbox) | 4.6 s |

Input: -25.9 LUFS integrated, -9.8 dBTP before normalisation.

**Plan (#4).**

1. Run the chain once to a float WAV.
2. Run `ebur128=peak=true` and parse I and true peak.
3. Compute gain = -14 - I and apply `volume=<gain>dB,alimiter=limit=<-1.5 dBTP linear>:level=false:attack=5:release=50`. For true-peak safety, run the limiter at 4x oversampling (`aresample=192000,alimiter…,aresample=48000`). That still costs far less than loudnorm, because it runs on one pass rather than inside the loudness analysis.
4. Write AAC.
5. Reuse the measured I and peak in QA (store them in `out/.mixkey` metadata) and keep only `silencedetect`, or run it on the voice track at 8 kHz.

Expected about 9–10 s instead of 28 s for 13 min, so about 2 min → about 40 s per hour. Quality: linear gain keeps the voice/music balance and dynamics. Single-pass loudnorm falls back to dynamic mode, which changes gain over time.

**Chunking.** The filter chain is stateful (compressor, ducking), so chunked parallel mixing would need overlaps. Not worth it after the change above. AAC could be encoded per chapter and concatenated (AAC priming makes this fiddly); skip.

**QA.** One ffmpeg process per sampled frame, about 0.1–0.3 s each; for an hour with 15 chapters × 12 frames that is about 30–50 s. Use a single ffmpeg pass with a `select` filter listing all timestamps, or reuse the preview's stills. Gain: about 30 s per hour. Effort S.

**Sources:**

- FFmpeg loudnorm docs (dynamic vs linear mode, 192 kHz upsampling): https://ffmpeg.org/ffmpeg-filters.html#loudnorm
- ebur128: https://ffmpeg.org/ffmpeg-filters.html#ebur128

### 2.8 Ingest and OCR

**What the code does.** Page rasterisation runs in parallel subprocesses (≤ 8), as JPEG at a fixed long side. Text extraction runs per page. OCR (macOS Vision via `ocrmac`, falling back to tesseract) runs **sequentially at 220 dpi**, only for pages with fewer than 25 characters and image coverage over 30%. `find_tables` runs per page, sequentially. Each source is cached by content hash.

**Options:**

1. Parallel OCR for scanned PDFs: reuse the `_render_pages` worker pattern with a pool of 4–6. Vision OCR is about 0.3–1 s per page, so a 200-page scan drops from minutes to under a minute.
2. Render OCR pixmaps at about 200 dpi. Vision accuracy is flat above about 150–200 dpi for body text. Minor.
3. Reuse the already rasterised page JPEG for OCR when its resolution is high enough, instead of rasterising again.
4. Skip `find_tables` on pages without ruling lines or grid-like drawings. It is the slowest PyMuPDF call on long text PDFs.

All are low priority: ingest is seconds for typical inputs and cached.

ocrmac: MIT, https://github.com/straussmaximilian/ocrmac

### 2.9 System level: memory, scheduling, energy, disk, app

- **Memory budget (48 GB).** The 27B nvfp4 MLX runner is about 28 GB at 16k context with 4 slots, according to `ollama ps`. Nine Chrome workers plus ffmpeg are about 4–6 GB (estimate; measure in the benchmark). Nine Kokoro processes are about 3–5 GB (fp32 ONNX plus runtime; estimate). mlx-whisper large-v3-turbo is about 1.6 GB. Running everything at once does not fit comfortably with the OS and apps.
  - **Rule:** directing (GPU-heavy), then unload (`POST /api/generate {"model":…, "keep_alive":0}`), then TTS (CPU), then Manim and render (CPU + GPU), then mix.
  - With #10, overlap only CPU-bound TTS and Manim with GPU-bound LLM generation, and limit TTS to 4 processes while the LLM is resident.
  - Cap workers from `vm_stat` free plus inactive pages, not total RAM.
- **Cores.** macOS schedules by QoS. Run render workers and TTS at default QoS when the user is waiting. Offer a "background" mode (`taskpolicy -c utility` or `os.setpriority`) that pushes work toward efficiency cores: slower, but cool and quiet on battery.
- **Thermals and battery.** A sustained 100% load on all cores plus GPU will throttle on a laptop. For hour renders, prefer about 8 workers over "all cores" (the measured optimum anyway). When on battery (`pmset -g batt`), default to background mode and warn.
- **Disk growth** (per hour of output, from measured ratios):

  | Item | Size per hour |
  |---|---|
  | Phrase cache (24 kHz mono int16) | about 170 MB |
  | `voice.wav` | about 170 MB |
  | Music `.npy` cache | about 640 MB |
  | `music.flac` | about 90 MB |
  | Render units | 50–200 MB |
  | `render/video.mp4` (copy of the units) | 50–200 MB |
  | Final file | 50–250 MB |
  | Manim frames | 1.5–3 MB per clip-second, as JPEG |

  Current projects total 1.1 GB.

  **Cleanup policy:**
  - Drop or convert the music `.npy` cache (#8).
  - Delete `render/video.mp4` after a successful mix, since it can be rebuilt by stream copy from the units in seconds.
  - Store `voice.wav` as FLAC (about half the size).
  - Keep render units, phrase caches and Manim frames, since they make edits cheap, but run an LRU sweep across projects with a total cap (default 20 GB, shown in the app's storage view, which already lists sizes).
  - Delete `director/cache` answers older than 30 days.
- **App idle cost.** The job loop wakes every 0.7 s (cheap). The web UI polls `/api/jobs` every 2.5 s and state every 30 s even when the tab is hidden. Pause on `document.hidden`. `core.commands()` spawns `studio -h` (a Python start plus extension imports) whenever its 20-s cache expires; raise the TTL to the engine file's mtime. Small energy win; effort S.

---

## 3. Things NOT worth doing

- **VideoToolbox for final output.** 3–4x larger files at equal SSIM; x264 is already far faster than capture. Fine only for draft renders.
- **Raising render workers past about 8–10.** The code comment and Remotion's guidance agree: contention, not idle cores, limits it.
- **WebP or PNG (non-fast) screenshots.** 2–3x slower capture (36 and 63 fps against 118).
- **CoreML EP for kokoro-onnx.** Measured 2.8x against 2.5x realtime per process, plus a 2.6 s compile per process; dynamic shapes keep it off the ANE.
- **int8 Kokoro.** Spectral correlation 0.916 against fp32: an audible voice change.
- **mlx-lm (vanilla) instead of Ollama.** No prefix cache and no request scheduler; prefill was no better in the published benchmark. Revisit only if the mxfp4 prefill test (§2.1, item 5) shows a large gap.
- **`HeadlessExperimental.beginFrame`.** Linux chrome-headless-shell only.
- **Remotion's patched Chromium / shared-memory capture.** A custom browser build to maintain, and the Remotion license. Copy the idea only if Chromium ever ships it upstream.
- **WebCodecs in-page encoding.** It needs canvas capture (drawElement) first, and HyperFrames itself limits it to one worker. Parallel workers plus x264 already win.
- **Chunked or parallel loudness processing.** After the linear-gain change the whole mix is about 40 s per hour.
- **Smaller-than-4-bit or 9B-only models for scripting.** Script quality is the product; speed should come from scheduling and prefill, not a weaker writer.
- **Manim OpenGL renderer.** Visual differences, and Cairo is already about realtime.

---

## 4. Benchmark protocol (run on a quiet machine)

### 4.1 Setup

1. Plug in the laptop, close other apps, disable Spotlight indexing of `~/VideoStudio` (`mdutil -i off` for that volume if separate), and set Low Power Mode off.
2. Wait until `uptime` load is below 1.0. Run `sudo purge` between runs.
3. Unload models: `curl -s localhost:11434/api/ps`, then post `keep_alive:0` for each loaded model.
4. Record the environment once:
   ```bash
   sw_vers; sysctl -n machdep.cpu.brand_string hw.memsize
   ollama --version; ffmpeg -version | head -1
   ~/VideoStudio/.venv/bin/python -c "import onnxruntime,kokoro_onnx,manim,playwright;print(onnxruntime.__version__)"
   ```
   Also record `ollama show qwen3.8:27b | head -20` and `shasum -a 256 ~/VideoStudio/models/*.onnx`.
5. Repeat each measurement **3 times** and report the median. Discard the first run of the session (cold caches) but report it separately as "cold".

### 4.2 Fixed test projects

Create them under `~/VideoStudio/projects/bench-*`. Specs are committed as JSON, so the LLM is out of the loop for the engine benchmarks. Each has ≥ 1 Manim template scene and ≥ 1 `model3d` scene.

| Project | Content | Purpose |
|---|---|---|
| `bench-explainer-3m` | landscape, 1 chapter, about 25 scenes, 3 min; mix of bullets, plot, code, diagram, 1 Manim (`attention` template), 1 `model3d` | everyday case |
| `bench-lecture-15m` | landscape, 5 chapters, about 110 scenes, 15 min; 2 Manim, 1 model3d, 6 `page` visuals from a 20-page PDF in `sources/` | chaptered caching and ingest |
| `bench-lecture-60m` | landscape, 15 chapters, about 420 scenes, generated by a script (like `test-core-long/gen_spec.py`) with deterministic text; 4 Manim, 2 model3d | scale, memory, mix time |
| `bench-short-60s` | vertical, 1 chapter, about 9 scenes, 55–60 s, `wordTiming: whisper` (and later `kokoro`), 1 Manim, 1 model3d | shorts path, alignment cost |

For the director benchmark use a fixed prompt plus fixed sources, with `--project bench-auto-*`, the LLM cache cleared (`director/cache`), and one model configuration per run:

```bash
studio auto "Why binary search is O(log n)" --mode short --minutes 0.75 --llm local
studio auto --mode lecture --sources <fixed 20-page PDF> --minutes 15 --llm local
```

### 4.3 Commands and per-stage metrics

Wrap every command in `/usr/bin/time -l` (macOS gives max RSS and user/sys time). Sample system memory with `vm_stat 1` and power with `sudo powermetrics --samplers cpu_power,gpu_power -i 1000` in the background. Run the stages separately so each is attributable:

```bash
P=bench-lecture-15m
rm -rf ~/VideoStudio/projects/$P/{audio,render,out,qa,cache,timeline.json}   # cold run
for s in tts build preview render music mix qa; do
  /usr/bin/time -l ~/VideoStudio/bin/studio $s $P > logs/$P-$s.log 2> logs/$P-$s.time
done
```

Then run the warm path: run `studio make $P` again and change one sentence in chapter 3 (edit loop). Record what was re-synthesised and re-rendered.

**Record per stage:** wall time, user + sys CPU time, peak RSS of the parent, and the sum over children. For render, use `ps -o rss` sampling, because the workers are spawned processes. Also record:

- Free memory minimum and swap used (from `vm_stat`/`sysctl vm.swapusage`).
- Average CPU and GPU package power (W), and energy (J = W × s).
- Output size, plus disk growth of the project folder (`du -sk` before and after).

**Stage-specific counters:**

- TTS: phrases, seconds of audio, realtime factor, alignment seconds.
- Render: frames, captured/reused counts (from the log line), fps, workers.
- LLM: calls, retries, prefill tokens and decode tokens per call. Get these from Ollama's non-streaming fields or the final stream chunk (`prompt_eval_count`, `prompt_eval_duration`, `eval_count`, `eval_duration`; log them in `ask_json`). Also the prefix-cache `cached=` tokens from the server log, and the time spent waiting for the first byte.

### 4.4 Quality checks (must pass for any optimisation)

1. **Reference render.** Before any change, render each bench project with the current code and keep `out/*.mp4`, `audio/voice.wav` and `render/units/` as `ref/`.
2. **Video:**
   ```bash
   ffmpeg -i new.mp4 -i ref.mp4 -lavfi "[0:v][1:v]ssim=stats_file=ssim.log;[0:v][1:v]psnr=stats_file=psnr.log" -f null -
   ```
   Report mean and minimum per-frame SSIM and PSNR, plus the worst 10 frames with timestamps. Pass: mean SSIM ≥ 0.995 and minimum frame SSIM ≥ 0.97 for changes that should be visually neutral (capture format, scheduling, units). For intentional quality changes (colour tagging, PNG capture, Manim extraction), compare both against a **lossless reference**: the same project rendered with PNG capture and `-c:v libx264rgb -crf 0` (or FFV1). Require new PSNR ≥ old PSNR.
3. **Frame exactness.** `ffprobe -count_frames` must give identical frame count and duration (±1 frame) against the reference. Each chapter must start on the same frame (`ffprobe -show_chapters`).
4. **Colour.** `ffprobe -show_streams` must report `pix_fmt=yuv420p`, `color_range=tv`, `color_space=bt709` after #6.
5. **Audio:**
   - Integrated loudness -14 ± 0.5 LUFS and true peak ≤ -1.0 dBTP (`ffmpeg -af ebur128=peak=true`).
   - LRA within ±1 LU of the reference or lower.
   - Voice-only correlation against the reference ≥ 0.999 when TTS should be unchanged (#5 model swap). Compute it with numpy on `audio/cache/*.wav` pairs; lengths must be equal ±1 ms.
6. **Captions/timing.** With Kokoro timings (#5), the mean absolute word-start difference against whisper alignment must be ≤ 80 ms on `bench-short-60s`, with no word misplaced by > 250 ms. Cue times in `timeline.json` must be equal ±1 frame unless the mode changed.
7. **QA report.** `studio qa` must pass the same checks as the reference, with no new layout issues.
8. **Determinism.** Rendering the same project twice must give byte-identical units if x264 threads are pinned. Otherwise SSIM 1.0 per frame.
9. **LLM quality** (for routing and model changes only). Use 5 fixed prompts × 2 modes. Run the existing validators (`director/validate.py` problems count, fallbacks, cues dropped, coverage_core). Do a blind side-by-side human rating of the scripts on a 1–5 scale. Pass: no increase in fallbacks or validation problems, and mean rating within 0.25 of the reference.

### 4.5 Pass criteria for adopting an optimisation

- Every quality check in 4.4 passes.
- The median wall time of the targeted stage improves ≥ 10%, or energy improves ≥ 15% at equal wall time.
- No other stage regresses > 5%, and peak memory does not rise > 10% (except when explicitly trading memory for time).
- Results are recorded in `docs/research/performance-results.md` (one table per project: stage, before, after, Δ, quality metrics). Each row lists the git diff or commit it measured.

### 4.6 Targets to aim for (to check, not promises)

| Case | Now (observed/estimated) | Target |
|---|---|---|
| Local short, end to end (LLM included) | 25 min | ≤ 5 min |
| 60-min lecture, engine only (tts → qa, cold) | about 15–25 min estimated (whisper off) | ≤ 10 min |
| 60-min lecture, one-sentence edit in chapter 3 | full chapter-3 re-render plus mix | ≤ 90 s |
| Mix per hour | about 2 min | ≤ 45 s |
| TTS + word timing for a 60-s short | 36 s | ≤ 10 s |

---

## 5. Requests to other streams (from this research)

- **LOCAL:** #1, #2, #3, #7 (unload before engine stages), #10, and phase-ordered model routing (§2.1, item 4). Log `prompt_eval_count`, `prompt_eval_duration`, `eval_count` and `eval_duration` per call in `timings.json`.
- **CORE:** #4, #5, #6, #8, #9; drop `+faststart` on the intermediate render; single-pass QA frame grabs; memory-aware `default_workers`; FLAC voice; cleanup of `render/video.mp4` after mix.
- **INGEST:** Manim cache key not tied to exact duration; shared Tex cache; higher-quality frame extraction; parallel OCR.
- **APP:** pause polling when hidden; don't start renders while a director job holds the model; storage view with an LRU cap.
- **ENV:** add `model-files-v1.1` `kokoro-v1.0.onnx` (fp32, with duration output) after the identity check. Optionally pull `qwen3.5:35b-a3b-nvfp4` and `qwen3.8:27b-dflash2-nvfp4` for the A/B tests.
