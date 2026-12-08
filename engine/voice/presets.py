"""Voice presets (named roles) and per-line direction (emote/style -> speed, pitch, pauses, energy).

A spec can say  "voice": "narrator-warm"  or  "voice": {"preset": "explainer", "speed": 1.05}  or the legacy
"voice": {"voice": "am_michael", "speed": 1.08}. Cast entries and per-line "voice" accept preset names too.
Keys a resolved voice config can carry (all optional, all part of the cache key):
  engine   "kokoro" (default) | "phonon" (optional second engine, see engines.py)
  voice    Kokoro voice id, or a blend "am_michael:0.6+am_fenrir:0.4" ("a+b" = 50/50), or "T/P": timbre from
           blend T, prosody (pitch level, intonation, rhythm) from blend P, e.g. "am_fenrir/am_onyx"
  speed    0.5..2.0 speaking rate (model-native: durations scale, pitch does not)
  pitch    semitones, -4..+4 (synthesize at speed/r, then resample by r: pitch and formants move together)
  pause    multiplier for punctuation pauses (1.0 = narrator defaults below)
  energy   0..1: how hard the mastering compresses / how forward the presence lift is (0.5 default)
  fx       "robot" | "radio" | "ps2" | "cutscene" | "npc" | "doc" | "bro" | "dry" | "room", or a chain "a+b" | None
  flat     True: monotone read (? and ! are read as statements; pauses still follow the marks)
  pause_var 0..1: sentence-end pauses vary by up to +-this fraction (deterministic per line), not metronomic
  gate_db  level (dBFS, 5 ms) under which the quiet part of each pause is set to digital zero (default -48)
  gain_db  per-voice level trim after loudness matching (dialogue balance)

Kokoro voice grades are from hexgrad/Kokoro-82M VOICES.md (A = best). Male Kokoro voices top out at C+, so the
male presets use blends of the C+ voices, which tends to smooth single-voice quirks (unverified by ear).
"""

GRADES = {"af_heart": "A", "af_bella": "A-", "af_nicole": "B-", "bf_emma": "B-", "af_aoede": "C+", "af_kore": "C+",
          "af_sarah": "C+", "am_fenrir": "C+", "am_michael": "C+", "am_puck": "C+", "af_alloy": "C", "af_nova": "C",
          "bf_isabella": "C", "bm_fable": "C", "bm_george": "C", "af_sky": "C-", "bm_lewis": "D+", "af_jessica": "D",
          "af_river": "D", "am_echo": "D", "am_eric": "D", "am_liam": "D", "am_onyx": "D", "bf_alice": "D", "bf_lily": "D",
          "bm_daniel": "D", "am_santa": "D-", "am_adam": "F+"}

MALE_BLEND = "am_michael:0.6+am_fenrir:0.4"
PRESETS = {
    # narration
    "narrator-warm":      {"voice": "af_heart", "speed": 1.0, "pause": 1.1, "energy": 0.4,
                           "about": "warm, unhurried female narrator (Kokoro's best-graded voice, A)"},
    "narrator-warm-male": {"voice": MALE_BLEND, "speed": 1.0, "pitch": -0.5, "pause": 1.1, "energy": 0.4,
                           "about": "warm male narrator: blend of the two best male voices, a touch deeper"},
    "narrator-energetic": {"voice": "af_bella", "speed": 1.12, "pause": 0.8, "energy": 0.7,
                           "about": "bright, fast female voice for shorts (A-)"},
    "narrator-energetic-male": {"voice": "am_puck:0.6+am_michael:0.4", "speed": 1.12, "pause": 0.8, "energy": 0.7,
                                "about": "bright, fast male voice for shorts"},
    "explainer":          {"voice": "af_heart", "speed": 1.05, "pause": 1.0, "energy": 0.5,
                           "about": "clear explainer pace, female"},
    "explainer-male":     {"voice": MALE_BLEND, "speed": 1.05, "pause": 1.0, "energy": 0.5,
                           "about": "clear explainer pace, male"},
    "explainer-british":  {"voice": "bf_emma", "speed": 1.02, "pause": 1.05, "energy": 0.45,
                           "about": "British female explainer (B-)"},
    "lecture":            {"voice": "af_heart", "speed": 0.98, "pause": 1.2, "energy": 0.35,
                           "about": "long-form lecture: slower, longer pauses, light compression"},
    "lecture-male":       {"voice": MALE_BLEND, "speed": 0.98, "pitch": -0.5, "pause": 1.2, "energy": 0.35,
                           "about": "long-form lecture, male"},
    # comedy / characters
    "deadpan":            {"voice": "am_michael", "speed": 0.94, "pitch": -1.0, "pause": 1.4, "energy": 0.3,
                           "about": "dry, slow, low; long beats before punchlines"},
    "hype":               {"voice": "am_puck", "speed": 1.18, "pitch": 0.5, "pause": 0.7, "energy": 0.9,
                           "about": "fast, pushed, loud-sounding"},
    "villain":            {"voice": "am_fenrir", "speed": 0.9, "pitch": -3.0, "pause": 1.3, "energy": 0.6,
                           "about": "deep and slow (pitch -3 st)"},
    "kid-safe-cartoon":   {"voice": "af_bella", "speed": 1.08, "pitch": 3.5, "pause": 0.9, "energy": 0.6,
                           "about": "bright cartoon character (+3.5 st)"},
    "robot-sidekick":     {"voice": "am_puck", "speed": 1.06, "pitch": 1.0, "pause": 0.9, "energy": 0.6, "fx": "robot",
                           "about": "friendly robot: ring-mod + comb 'vocoder' colour over a male voice"},
    # dialogue pairs (two clearly different speakers: gender, pitch and pace all differ)
    "duo-host":           {"voice": "af_heart", "speed": 1.08, "pause": 0.9, "energy": 0.55,
                           "about": "dialogue lead, female"},
    "duo-sidekick":       {"voice": "am_puck", "speed": 1.14, "pitch": 1.0, "pause": 0.8, "energy": 0.7,
                           "about": "dialogue sidekick, male, quicker and higher"},
    "duo-male":           {"voice": MALE_BLEND, "speed": 1.06, "pitch": -0.5, "pause": 0.9, "energy": 0.55,
                           "about": "dialogue lead, male"},
    "duo-female":         {"voice": "af_bella", "speed": 1.12, "pause": 0.85, "energy": 0.65,
                           "about": "dialogue partner, female, brighter"},
    # ---- viral-shorts voices (V-VOICE2, docs/research/shorts-voices.md). "T/P" voices take the timbre half of the
    # Kokoro style from T and the prosody half (pitch level, intonation, rhythm) from P: am_onyx and bm_daniel give
    # the lowest/flattest delivery of the stock voices (measured F0 SD 2.5 / 2.9 st vs 4-5.4 for the rest).
    # f0/sex/accent are measured/descriptive metadata (used to keep a dialogue's voices apart), not synthesis keys.
    # gate_db -40 (default -48): pauses are gated a little harder, so the room/lo-fi colour leaves less between words.
    "ps2-narrator":       {"voice": "am_fenrir/am_onyx", "speed": 0.92, "pitch": -0.5, "pause": 1.3, "energy": 0.55, "gate_db": -40,
                           "fx": "cutscene", "f0": 85, "sex": "m", "accent": "us",
                           "about": "deep, flat 'game cutscene' narrator: Fenrir's colour with Onyx's low monotone; 22 kHz "
                                    "band-limit, subtle 12-bit grit, small room"},
    "ps2-npc":            {"voice": "am_puck/bm_daniel", "speed": 1.0, "pause": 0.9, "energy": 0.4, "gate_db": -40, "flat": True,
                           "fx": "npc", "f0": 126, "sex": "m", "accent": "us",
                           "about": "flat background-NPC bark: monotone mid voice through a 300 Hz-6 kHz console speaker"},
    "finance-bro":        {"voice": "am_eric:0.5+am_puck:0.5/am_eric", "speed": 1.15, "pause": 0.75, "energy": 0.85, "gate_db": -40,
                           "fx": "bro", "f0": 156, "sex": "m", "accent": "us",
                           "about": "overconfident hustle/finance bro: quick, high-set, close saturated podcast mic"},
    "mockumentary":       {"voice": "bm_george/bm_daniel", "speed": 1.0, "pause": 1.25, "energy": 0.45, "gate_db": -40, "fx": "doc",
                           "f0": 122, "sex": "m", "accent": "uk",
                           "about": "dry British documentary narrator: level, unimpressed, small interview room"},
    "town-narrator":      {"voice": "am_michael:0.5+am_liam:0.5/bm_daniel", "speed": 1.25, "pause": 0.85, "energy": 0.5, "gate_db": -40,
                           "flat": True, "f0": 123, "sex": "m", "accent": "us",
                           "about": "'In this town...' story narrator: calm, flat, matter-of-fact, 3.5+ words/s, clean"},
    "town-narrator-f":    {"voice": "af_sarah/bf_emma", "speed": 1.22, "pause": 0.85, "energy": 0.5, "gate_db": -36, "flat": True,
                           "f0": 182, "sex": "f", "accent": "us",
                           "about": "female 'In this town...' narrator: level, even, unexcited, clean"},
    # "You met me at a very ___ time in my life" cutscene monologue (matched to measurements of reference shorts:
    # ~2.4 words/s over the whole read, 0.3-2 s uneven pauses between short sentences, dull 4-5 kHz top end, dry).
    "cutscene-monologue": {"voice": "am_michael:0.5+am_fenrir:0.5/bm_daniel:0.6+am_onyx:0.4", "speed": 0.95, "pause": 1.9,
                           "pause_var": 0.6, "energy": 0.45, "gate_db": -40, "fx": "dry", "f0": 108, "sex": "m", "accent": "us",
                           "about": "calm, low, dry, slightly bored first-person monologue to camera; uneven sentence pauses"},
    "cutscene-friend":    {"voice": "am_puck/am_eric", "speed": 1.08, "pause": 1.0, "pause_var": 0.4, "energy": 0.6,
                           "gate_db": -40, "fx": "dry", "f0": 155, "sex": "m", "accent": "us",
                           "about": "the monologue's friend: higher (+6 st), quicker, livelier, same dry cutscene sound"},
    # PS2-cutscene / "maxim" monologue (audio profile "ps2cutscene", engine/audio_profiles.py; docs/research/maxim-audio.md).
    # Re-measured against four references: they speak at 3.5-3.8 words/s between pauses (cutscene-monologue: 2.8),
    # mid pitch (~140-165 Hz by the same estimator; cutscene-monologue 118) and normal intonation (F0 SD 4-6 st;
    # cutscene-monologue's onyx/daniel prosody flattens it to 2.1). So: the plain Michael+Fenrir blend (no prosody
    # split, F0 137 Hz, SD 3.7 st), 1.22x (3.6-3.8 words/s by model timing), short 0.32 s sentence pauses, the `maxim` EQ.
    "maxim-monologue":    {"voice": "am_michael:0.5+am_fenrir:0.5", "speed": 1.22, "pause": 1.0, "sentence": 0.32, "pause_var": 0.35,
                           "energy": 0.5, "gate_db": -40, "fx": "maxim", "f0": 137, "sex": "m", "accent": "us",
                           "about": "PS2-cutscene monologue matched to the references: mid-pitched, natural (not flattened) "
                                    "intonation, brisk 3.6 words/s, short beats, dull band-limited top, dry"},
    # PS2 cast: each differs from the others in sex, accent, pitch (>= ~1.5 st) or pace, so a dialogue never pairs
    # two voices that sound alike (see cast_for()).
    "ps2-hero":           {"voice": "am_fenrir", "speed": 0.98, "pitch": -0.5, "pause": 1.1, "energy": 0.6, "gate_db": -40, "fx": "ps2",
                           "f0": 129, "sex": "m", "accent": "us", "about": "dead-serious protagonist, game-voice lo-fi"},
    "ps2-boss":           {"voice": "bm_lewis", "speed": 0.92, "pause": 1.2, "energy": 0.6, "gate_db": -40, "fx": "ps2",
                           "f0": 80, "sex": "m", "accent": "uk", "about": "very low, slow British boss / investor"},
    "ps2-sidekick":       {"voice": "am_puck/am_santa", "speed": 1.12, "pitch": 1.0, "pause": 0.85, "energy": 0.7, "gate_db": -36,
                           "fx": "ps2", "f0": 171, "sex": "m", "accent": "us", "about": "high, bouncy, excitable sidekick"},
    "ps2-intern":         {"voice": "am_liam", "speed": 1.12, "pitch": 2.5, "pause": 0.85, "energy": 0.6, "gate_db": -40, "fx": "ps2",
                           "f0": 142, "sex": "m", "accent": "us", "about": "young, quick, slightly nervous intern"},
    "ps2-heroine":        {"voice": "af_kore", "speed": 1.02, "pause": 1.0, "energy": 0.6, "gate_db": -36, "fx": "ps2",
                           "f0": 148, "sex": "f", "accent": "us", "about": "low, composed female lead"},
    "ps2-bright":         {"voice": "af_bella", "speed": 1.08, "pause": 0.9, "energy": 0.65, "gate_db": -40, "fx": "ps2",
                           "f0": 197, "sex": "f", "accent": "us", "about": "bright, lively female character"},
    "ps2-npc-f":          {"voice": "af_sarah/bf_emma", "speed": 1.0, "pause": 0.9, "energy": 0.4, "gate_db": -36, "flat": True,
                           "fx": "npc", "f0": 186, "sex": "f", "accent": "us", "about": "flat female NPC bark"},
    "ps2-elder":          {"voice": "bm_george/am_santa", "speed": 0.88, "pitch": -1.0, "pause": 1.3, "energy": 0.45, "gate_db": -36,
                           "fx": "ps2", "f0": 148, "sex": "m", "accent": "uk", "about": "slow, sing-song British elder"},
    # ---- voice3: plain / clean variants to A/B against the DSP-heavy presets above (samples/voice3/, measurements in
    # docs/research/shorts-voices.md). Stock voice or a simple weighted blend, no pitch shift, no T/P split, no lo-fi:
    # only the gentle "clean" EQ and the usual mastering. "sentence" = seconds of silence after a sentence. No f0/sex
    # metadata on purpose: they stay out of the automatic cast pools (each sounds like its original's twin).
    "explainer-plain":    {"voice": "af_heart", "speed": 1.0, "pause": 1.0, "sentence": 0.5, "energy": 0.45,
                           "about": "plain af_heart at speed 1.0 with 0.5 s between sentences (the reference repo's default)"},
    "cutscene-monologue-clean": {"voice": "am_michael:0.5+am_fenrir:0.5", "speed": 0.98, "pause": 1.3, "sentence": 0.75,
                                 "pause_var": 0.5, "energy": 0.45, "fx": "clean",
                                 "about": "cutscene monologue without the lo-fi: Michael+Fenrir blend, no split or band-limit"},
    "finance-bro-clean":  {"voice": "am_eric:0.5+am_puck:0.5", "speed": 1.1, "pause": 0.8, "energy": 0.7, "fx": "clean",
                           "about": "finance bro without saturation or the Eric prosody split; quick and clean"},
    "ps2-intern-clean":   {"voice": "am_puck:0.6+am_liam:0.4", "speed": 1.08, "pause": 0.85, "energy": 0.6, "fx": "clean",
                           "about": "young intern without the +2.5 st pitch shift or lo-fi: Puck+Liam blend"},
    # ---- natural local engine: Qwen3-TTS (voice/qwen_engine.py; Apache-2.0, runs in its own venv on the Apple GPU).
    # The voice is cast in words ("persona"): a natural person, no theatrical mood words. Each line is spoken with the
    # same synthetic designed voice. No speed/pitch control: pace comes from the persona. "fallback" = the Kokoro
    # preset used when Qwen3-TTS is not installed or fails.
    "natural-explainer":  {"engine": "qwen", "voice": "designed", "fallback": "explainer-plain", "sentence": 0.5,
                           "persona": "A woman in her early thirties with a warm, clear, mid-pitched American voice, "
                                      "explaining something to a smart friend across the table. Natural pace and normal "
                                      "volume, relaxed and genuinely interested.",
                           "about": "Qwen3-TTS: warm, clear explainer talking to a smart friend"},
    "natural-host":       {"engine": "qwen", "voice": "designed", "fallback": "duo-host", "pause": 0.9,
                           "persona": "A woman in her late twenties with a clear, medium-pitched American voice, curious and "
                                      "quick. She asks the questions a viewer would ask and reacts honestly, casual and "
                                      "conversational, never squeaky.",
                           "about": "Qwen3-TTS dialogue host: bright, curious, asks the viewer's questions"},
    "natural-guide":      {"engine": "qwen", "voice": "designed", "fallback": "explainer-male", "pause": 1.0,
                           "persona": "A man in his late thirties with a calm, low-medium, clear American voice. He explains "
                                      "patiently and plainly, friendly, unhurried, like a good teacher off the clock.",
                           "about": "Qwen3-TTS dialogue guide: calm male explainer (pairs with natural-host)"},
    "natural-cutscene":   {"engine": "qwen", "voice": "designed", "fallback": "cutscene-monologue", "pause": 1.4,
                           "sentence": 0.8, "pause_var": 0.5,
                           "persona": "A young American man in his mid twenties, talking to camera. Low-medium pitch, calm "
                                      "and dry, slightly bored but confident, understated. Unhurried, plain conversational "
                                      "delivery at normal volume.",
                           "about": "Qwen3-TTS: calm, dry, slightly bored confident young man (met-me monologue)"},
    # same persona as natural-cutscene (so the same designed voice; measured 3.64 words/s, F0 SD 4.1 st, inside the
    # references' ranges) with the reference-matched `maxim` EQ (raw Qwen output reaches 9-10 kHz; the refs ~5 kHz)
    # and the profile's short sentence pauses.
    "natural-maxim":      {"engine": "qwen", "voice": "designed", "fallback": "maxim-monologue", "pause": 1.0,
                           "sentence": 0.32, "pause_var": 0.35, "fx": "maxim", "gate_db": -40,
                           "persona": "A young American man in his mid twenties, talking to camera. Low-medium pitch, calm "
                                      "and dry, slightly bored but confident, understated. Unhurried, plain conversational "
                                      "delivery at normal volume.",
                           "about": "Qwen3-TTS PS2-cutscene monologue: natural-cutscene's voice with the reference-matched EQ"},
    "natural-finance-bro": {"engine": "qwen", "voice": "designed", "fallback": "finance-bro", "pause": 0.8,
                            "persona": "An American man in his late twenties who talks fast, with barely a pause between "
                                       "sentences, and total confidence, like he is recording a podcast about his own "
                                       "success. Mid-pitched voice, energetic, a bit pleased with himself, casual.",
                            "about": "Qwen3-TTS: fast, overconfident hustle/finance bro"},
    "natural-intern":     {"engine": "qwen", "voice": "designed", "fallback": "ps2-intern", "pause": 0.9,
                           "persona": "A young American man around twenty-one, first week at a new job. Light, slightly high "
                                      "voice, quick and eager, a little unsure of himself but trying to sound on top of it.",
                           "about": "Qwen3-TTS: young, quick, slightly nervous intern"},
    "natural-town-narrator": {"engine": "qwen", "voice": "designed", "fallback": "town-narrator", "pause": 0.85,
                              "persona": "An American man in his thirties telling a short story about a strange town. "
                                         "Mid-low voice, calm, even and matter-of-fact. He talks at a brisk, steady pace with "
                                         "short pauses, plain and unexcited.",
                              "about": "Qwen3-TTS: calm, matter-of-fact 'In this town...' narrator"},
    "natural-mockumentary": {"engine": "qwen", "voice": "designed", "fallback": "mockumentary", "pause": 1.2,
                             "persona": "A British man in his forties narrating a documentary about ordinary people. Level, "
                                        "dry and unimpressed, clear diction, measured pace, quietly wry.",
                             "about": "Qwen3-TTS: dry British documentary narrator"},
    # optional second engine (Phonon 31M, Apache-2.0 stock catalog voices; `pip install ptts`). Speed is not a model
    # control there (only the pause model uses it); pitch shifts also change tempo.
    "phonon-narrator":    {"engine": "phonon", "voice": "Miles", "pause": 1.0, "energy": 0.45,
                           "about": "Phonon 'Miles': resonant, decisive male narrator"},
    "phonon-explainer":   {"engine": "phonon", "voice": "Harper", "pause": 1.0, "energy": 0.5,
                           "about": "Phonon 'Harper': modern, confident, friendly female"},
    "phonon-energetic":   {"engine": "phonon", "voice": "Easton", "pause": 0.8, "energy": 0.7,
                           "about": "Phonon 'Easton': punchy, close, cuts through a music bed (shorts)"},
    "phonon-hype":        {"engine": "phonon", "voice": "Russell", "pause": 0.75, "energy": 0.85,
                           "about": "Phonon 'Russell': high-energy, pushing"},
    "phonon-villain":     {"engine": "phonon", "voice": "Vyrmathrax the Ancient", "pause": 1.3, "energy": 0.6,
                           "about": "Phonon character voice: ancient dragon, very low and slow (synthetic character)"},
    "phonon-kid":         {"engine": "phonon", "voice": "Fennick the Young Elf", "pause": 0.95, "energy": 0.55,
                           "about": "Phonon character voice: curious ten-year-old elf boy, never shrill"},
    "phonon-duo-host":    {"engine": "phonon", "voice": "Harper", "pause": 0.9, "energy": 0.55,
                           "about": "Phonon dialogue lead, female"},
    "phonon-duo-sidekick": {"engine": "phonon", "voice": "Micah", "pause": 0.8, "energy": 0.7,
                            "about": "Phonon dialogue sidekick, male, buoyant"},
}

# per-line direction. Multipliers/offsets applied on top of the speaker's preset.
EMOTES = {
    "neutral":   {},
    "happy":     {"speed": 1.04, "pitch": 0.6, "energy": 0.1},
    "laugh":     {"speed": 1.06, "pitch": 0.9, "energy": 0.15},
    "excited":   {"speed": 1.08, "pitch": 1.0, "energy": 0.2, "pause": 0.85},
    "shocked":   {"speed": 1.06, "pitch": 1.2, "energy": 0.2, "lead": 0.12},
    "angry":     {"speed": 1.05, "pitch": -0.4, "energy": 0.3},
    "sad":       {"speed": 0.9, "pitch": -0.8, "energy": -0.2, "pause": 1.3},
    "thinking":  {"speed": 0.93, "pause": 1.3, "lead": 0.15},
    "confused":  {"speed": 0.95, "pitch": 0.4, "pause": 1.2},
    "skeptical": {"speed": 0.95, "pitch": -0.3, "pause": 1.25},
    "smug":      {"speed": 0.96, "pitch": -0.4, "pause": 1.15},
    "deadpan":   {"speed": 0.93, "pitch": -0.6, "pause": 1.4, "energy": -0.15, "lead": 0.2},
    "whisper":   {"speed": 0.95, "energy": -0.3, "gain_db": -5.0},
    "punchline": {"lead": 0.45, "speed": 0.97},
}
META = ("about", "f0", "sex", "accent")  # descriptive preset keys, never passed to synthesis
DEFAULT_PAUSES = {"comma": 0.16, "clause": 0.24, "dash": 0.22, "sentence": 0.36, "question": 0.4, "ellipsis": 0.55}


def resolve(cfg):
    """Expand a preset name in cfg["preset"] or cfg["voice"]; explicit keys in cfg win over the preset."""
    cfg = dict(cfg or {})
    name = cfg.pop("preset", None)
    if not name and cfg.get("voice") in PRESETS:
        name = cfg.pop("voice")
    if name:
        if name not in PRESETS:
            raise ValueError(f"unknown voice preset {name!r} (known: {', '.join(sorted(PRESETS))})")
        base = {k: v for k, v in PRESETS[name].items() if k not in META}
        base.update(cfg)
        base["_preset"] = name
        cfg = base
    return cfg


def apply_emote(cfg, emote=None, style=None):
    """cfg with a line's emote/style folded in (speed and pause multiply, pitch/energy add)."""
    out = dict(cfg)
    for name in (emote, style):
        e = EMOTES.get(str(name or "").lower().strip())
        if not e:
            continue
        out["speed"] = round(float(out.get("speed", 1.0)) * e.get("speed", 1.0), 4)
        out["pause"] = round(float(out.get("pause", 1.0)) * e.get("pause", 1.0), 4)
        out["pitch"] = round(float(out.get("pitch", 0.0)) + e.get("pitch", 0.0), 3)
        out["energy"] = round(min(1.0, max(0.0, float(out.get("energy", 0.5)) + e.get("energy", 0.0))), 3)
        if e.get("gain_db"):
            out["gain_db"] = float(out.get("gain_db", 0.0)) + e["gain_db"]
        if e.get("lead"):
            out["lead"] = max(float(out.get("lead", 0.0)), e["lead"])
    return out


ENGINE_LABELS = {"kokoro": "Kokoro (local)", "phonon": "Phonon (local)", "qwen": "Qwen3-TTS (local, natural)"}


def describe():
    out = {}
    for k, v in PRESETS.items():
        e = v.get("engine") or "kokoro"
        g = GRADES.get(v["voice"].split("/")[0].split(":")[0].split("+")[0]) if e == "kokoro" else None
        out[k] = dict(v, grade=g, engine=e, engine_label=ENGINE_LABELS.get(e, e))
    return out


# Default voices per low-poly / shorts style id (docs/research/lowpoly-presets.json ids). "cast" is in order of
# preference; cast_for() skips voices too close to ones already used. The director chooses which to apply.
STYLE_VOICES = {
    "founder-cutscene":      {"narrator": "cutscene-monologue", "cast": ["finance-bro", "ps2-intern", "ps2-boss", "ps2-heroine"]},
    "side-quest-accepted":   {"narrator": "finance-bro", "cast": ["ps2-hero", "ps2-npc-f", "ps2-npc", "ps2-boss"]},
    "choose-your-founder":   {"narrator": "cutscene-monologue", "cast": ["finance-bro", "ps2-intern", "ps2-heroine", "ps2-npc"]},
    "loading-screen-wisdom": {"narrator": "cutscene-monologue", "cast": []},
    "mockumentary-cutscene": {"narrator": "cutscene-monologue", "cast": ["cutscene-friend", "ps2-intern", "ps2-heroine", "ps2-boss"]},
    "maxim":                 {"narrator": "maxim-monologue", "cast": ["cutscene-friend", "ps2-intern", "ps2-heroine", "ps2-boss"]},
    "ps2-cutscene":          {"narrator": "maxim-monologue", "cast": ["cutscene-friend", "ps2-intern", "ps2-heroine", "ps2-boss"]},
    "met-me":                {"narrator": "cutscene-monologue", "cast": ["cutscene-friend", "finance-bro", "ps2-intern", "ps2-heroine"]},
    "ps2-cutscene-monologue": {"narrator": "cutscene-monologue", "cast": ["cutscene-friend", "ps2-intern", "ps2-heroine", "ps2-boss"]},
    "ps2-hustle-parody":     {"narrator": "cutscene-monologue", "cast": ["finance-bro", "ps2-intern", "ps2-boss", "ps2-bright"]},
    "ps2-day-in-the-life":   {"narrator": "finance-bro", "cast": ["ps2-intern", "ps2-heroine", "ps2-boss"]},
    "ps2-mission":           {"narrator": "cutscene-monologue", "cast": ["finance-bro", "ps2-intern", "ps2-boss", "ps2-npc-f"]},
    "ps2-npc-dialogue":      {"narrator": "ps2-npc", "cast": ["ps2-sidekick", "ps2-npc-f", "ps2-boss", "ps2-heroine"]},
    "in-this-city":          {"narrator": "town-narrator", "cast": ["ps2-intern", "ps2-elder", "ps2-heroine", "ps2-npc"]},
    "town-rule-story":       {"narrator": "town-narrator", "cast": ["ps2-intern", "ps2-elder", "ps2-heroine", "ps2-npc"]},
    "rule-town-lowpoly":     {"narrator": "town-narrator", "cast": ["ps2-intern", "ps2-elder", "ps2-heroine", "ps2-npc"]},
    "town-pov":              {"narrator": "town-narrator-f", "cast": ["ps2-bright", "ps2-boss", "ps2-intern"]},
    "town-news":             {"narrator": "mockumentary", "cast": ["ps2-bright", "ps2-elder", "ps2-intern"]},
    "toy-storytime":         {"narrator": "town-narrator-f", "cast": ["ps2-boss", "ps2-intern", "ps2-heroine"]},
    "lowpoly-ranking":       {"narrator": "cutscene-monologue", "cast": ["finance-bro", "ps2-intern", "ps2-bright"]},
    "cozy-diorama-loop":     {"narrator": None, "cast": []},
}


def _st(a, b):
    import math
    return abs(12 * math.log2(a / b)) if a and b else 99.0


def too_close(a, b, min_st=1.5):
    """Two presets that a listener could confuse: same sex and accent, pitch within min_st semitones, and the same
    effect chain. Unknown metadata never counts as close."""
    pa, pb = PRESETS.get(a, {}), PRESETS.get(b, {})
    if a == b:
        return True
    if not (pa.get("f0") and pb.get("f0")):
        return False
    return (pa.get("sex") == pb.get("sex") and pa.get("accent") == pb.get("accent") and pa.get("fx") == pb.get("fx")
            and _st(pa["f0"], pb["f0"]) < min_st)


def cast_for(style, n, used=()):
    """n character presets for a style: the style's cast list in order, then every other preset with metadata,
    skipping any too close to the narrator or to a voice already chosen. Falls back to repeats only if the whole
    catalogue is exhausted."""
    sv = STYLE_VOICES.get(style) or {}
    taken = [u for u in list(used) + [sv.get("narrator")] if u]
    pool = list(sv.get("cast") or []) + [k for k, v in PRESETS.items() if v.get("f0") and v.get("engine") != "phonon"]
    out = []
    for k in pool:
        if len(out) >= n:
            break
        if k in out or any(too_close(k, t) for t in taken + out):
            continue
        out.append(k)
    while len(out) < n:
        out.append(pool[len(out) % len(pool)])
    return out


# Kokoro preset -> its Qwen3-TTS counterpart, used by for_style() when natural voices are preferred. Kokoro stays
# the default (docs/research/shorts-voices.md, "voice3": no measure we have shows a clear naturalness win, and
# Qwen3-TTS is ~6x slower); STUDIO_VOICE_NATURAL=1 or prefs.json {"defaults": {"voice_natural": true}} opts in.
NATURAL = {"maxim-monologue": "natural-maxim", "cutscene-monologue": "natural-cutscene","cutscene-monologue-clean": "natural-cutscene",
           "finance-bro": "natural-finance-bro", "finance-bro-clean": "natural-finance-bro",
           "ps2-intern": "natural-intern", "ps2-intern-clean": "natural-intern", "town-narrator": "natural-town-narrator",
           "mockumentary": "natural-mockumentary", "explainer": "natural-explainer", "explainer-plain": "natural-explainer",
           "narrator-warm": "natural-explainer", "duo-host": "natural-host", "duo-male": "natural-guide"}


def prefer_natural():
    """True when natural (Qwen3-TTS) style defaults are asked for and the engine is installed."""
    import json, os
    from pathlib import Path
    v = os.environ.get("STUDIO_VOICE_NATURAL")
    if v is None:
        try:
            home = Path(os.environ.get("STUDIO_HOME", Path.home() / "VideoStudio")).expanduser()
            v = "1" if json.loads((home / "prefs.json").read_text()).get("defaults", {}).get("voice_natural") else "0"
        except (OSError, ValueError, AttributeError):
            v = "0"
    if v != "1":
        return False
    from . import qwen_engine
    return qwen_engine.available()


def for_style(style, n_cast=0, natural=None):
    """{"narrator": preset or None, "cast": [n_cast presets]} for a low-poly / shorts style id (None if unknown).
    natural=None follows prefer_natural(); natural voices replace the Kokoro ones that have a counterpart."""
    sv = STYLE_VOICES.get(style)
    if sv is None:
        return None
    out = {"narrator": sv["narrator"], "cast": cast_for(style, n_cast)}
    if natural if natural is not None else prefer_natural():
        used = set()

        def nat(p):  # each natural voice once, so two characters never share it
            q = NATURAL.get(p)
            if not q or q in used:
                return p
            used.add(q)
            return q
        out = {"narrator": nat(out["narrator"]), "cast": [nat(c) for c in out["cast"]]}
    return out
