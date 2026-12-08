"""Voice presets (named roles) and per-line direction (emote/style -> speed, pitch, pauses, energy).

A spec can say  "voice": "narrator-warm"  or  "voice": {"preset": "explainer", "speed": 1.05}  or the legacy
"voice": {"voice": "am_michael", "speed": 1.08}. Cast entries and per-line "voice" accept preset names too.
Keys a resolved voice config can carry (all optional, all part of the cache key):
  engine   "kokoro" (default) | "phonon" (optional second engine, see engines.py)
  voice    Kokoro voice id, or a blend "am_michael:0.6+am_fenrir:0.4" ("a+b" = 50/50)
  speed    0.5..2.0 speaking rate (model-native: durations scale, pitch does not)
  pitch    semitones, -4..+4 (synthesize at speed/r, then resample by r: pitch and formants move together)
  pause    multiplier for punctuation pauses (1.0 = narrator defaults below)
  energy   0..1: how hard the mastering compresses / how forward the presence lift is (0.5 default)
  fx       "robot" | "radio" | None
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
        base = {k: v for k, v in PRESETS[name].items() if k != "about"}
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


def describe():
    return {k: dict(v, grade=GRADES.get(v["voice"].split(":")[0].split("+")[0])) for k, v in PRESETS.items()}
