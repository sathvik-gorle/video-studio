"""Named audio profiles: one key in a spec selects a whole sound (voice, pacing, music bed, ambience, effects colour,
ducking and loudness) that was matched to measured references.

    "audio": "ps2cutscene"            (aliases: "maxim", "ps2-cutscene")
    "audio": {"profile": "ps2cutscene", "voice": "natural"}   # natural = the Qwen3-TTS twin of the profile's voice

apply(spec) fills only what the spec leaves unset (explicit spec keys always win), so a director can choose the profile
and still override any single part. studio.py calls apply() from resolve_spec(), and reads profile() for the mix
(ducking mode, music-under-voice level, loudness target) and the audio QA gates.

The numbers behind "ps2cutscene" are in docs/research/maxim-audio.md (three "you met me at a very X time in my life"
PS2-cutscene monologues and one Luca Maxim PS2-style short, measured with ffmpeg ebur128 + numpy/scipy, transcribed
with the local whisper).
"""
import copy
import hashlib

PROFILES = {
    "ps2cutscene": {
        "about": "PS2-cutscene monologue (the 'maxim' / 'you met me at a very X time' shorts): brisk mid-pitched dry "
                 "voice, an original dark lo-fi bed under the whole read at nearly the voice's level, no pumping",
        # voice: Kokoro preset by default, its Qwen3-TTS twin when natural voices are asked for
        "voice": "maxim-monologue",
        "voice_natural": "natural-maxim",
        # pacing (seconds). refs: first word at 0.0 s, sentence gaps 0.14-0.48 s with an occasional 1.1-2.1 s beat,
        # 0.04-1.24 s after the last word
        "spec": {"leadIn": 0.06, "sceneHead": 0.08, "sceneTail": 0.08},   # ~0.2 s between lines before the jitter
        "gapJitter": 0.2,      # + 0..0.2 s per line (a deterministic "pause" per scene): gaps 0.3-0.5 s, like the refs
        "closerBeat": 0.7,     # extra pause before the closing line (added as the second-to-last scene's "pause")
        "endTail": 1.0,        # recommended tail after the last word (the director's endTail/endHold win when set)
        # music: a produced slowed + reverb bed from the music library (engine/music_library.py, ~/VideoStudio/assets/music;
        # "bed": "auto" = by director style: met-me -> cutscene, ps2-cutscene -> maxim; or a mood name such as
        # "hustle-slowed", or "synth"), tiled on musical loop points, shallow word-timed ride. Without a library: the
        # numpy bed (music_sting.synth_bed) with set ambience, and one printed line. docs/research/reference-music.md
        "music": {"mood": "cutscene-bed", "ride": 1.5, "bed": "auto"},
        "speechOverPauses": 4.0,  # dB, K-weighted level of the speech minus the level in the pauses during the read: the
                                  # bed gain is solved for it from the stems (refs 2.4 / 2.7 / 3.2 / 4.1: bed right
                                  # under the voice; 4 = the clearest reference)
        "duck": "ride",           # no sidechain compressor (it pumped 7-11 dB inside the closing line before)
        # effects: lo-fi like everything else in the refs (nothing above ~6 kHz)
        "sfx": {"style": "retro", "lowpass": 6000},
        # master. refs: -24.7 / -21.5 / -12.4 / -10.8 LUFS, LRA 1.1-4.3, two of four clip at +0.2 dBTP. We master to the
        # platform norm (-14) with a true-peak ceiling instead of copying the clipping.
        "loudness": {"I": -14.0, "tol": 1.5, "tp_max": -1.0, "lra_max": 6.0},
        # QA ranges for this profile (audio_qa.py)
        "qa": {"speech_over_gap": (2.5, 7.0), "join_click_db": 12.0},
    },
}
ALIASES = {"maxim": "ps2cutscene", "ps2-cutscene": "ps2cutscene", "ps2_cutscene": "ps2cutscene", "cutscene": "ps2cutscene"}

OUTDOOR = ("slope", "ski", "golf", "beach", "street", "park", "field", "court", "course", "outdoor", "city", "roof", "lake",
           "mountain", "forest", "quad", "campus", "plaza", "pool", "parking", "downtown", "suburb", "town", "yard", "dock",
           "harbor", "track", "stadium", "garden", "trail", "desert", "airport_tarmac", "chairlift", "bridge")


def canon(name):
    if not name:
        return None
    n = str(name).strip().lower()
    n = ALIASES.get(n, n)
    return n if n in PROFILES else None


def selected(spec):
    """(profile name or None, options dict) from spec["audio"] / spec["audioProfile"]."""
    a = (spec or {}).get("audio", (spec or {}).get("audioProfile"))
    if isinstance(a, dict):
        return canon(a.get("profile")), a
    return canon(a), {}


def profile(spec):
    """The resolved profile dict for a spec, or None."""
    name, _ = selected(spec)
    return PROFILES.get(name) if name else None


def set_kind(scene):
    """"interior" | "outdoor" | None for a scene's 3D set (by its kind name)."""
    v = scene.get("visual") if isinstance(scene, dict) else None
    st = v.get("set") if isinstance(v, dict) else None
    kind = (st.get("kind") if isinstance(st, dict) else st) or ""
    if not kind:
        return None
    k = str(kind).lower()
    return "outdoor" if any(w in k for w in OUTDOOR) else "interior"


def scene_sets(spec):
    """Ambience kind per scene; a scene without its own set inherits the previous scene's."""
    out, cur = [], None
    for sc in spec.get("scenes") or []:
        k = set_kind(sc)
        cur = k or cur
        out.append(cur)
    if out and out[0] is None:  # leading scenes without a set take the first known one
        first = next((k for k in out if k), "interior")
        out = [k or first for k in out]
    return out


def apply(spec):
    """spec with the selected profile's defaults filled in where the spec is silent. Returns the same dict (mutated)."""
    name, opts = selected(spec)
    if not name:
        return spec
    p = PROFILES[name]
    spec["_audio"] = name
    nat = opts.get("voice")
    if nat is None:
        try:
            from voice import presets
            natural = presets.prefer_natural()
        except Exception:
            natural = False
    else:
        natural = str(nat).lower() == "natural"
    v = spec.get("voice")
    if not v or (isinstance(v, dict) and not (v.get("preset") or v.get("voice"))):
        base = dict(v) if isinstance(v, dict) else {}
        base["preset"] = p["voice_natural"] if natural else p["voice"]
        spec["voice"] = base
    for k, val in p["spec"].items():
        spec.setdefault(k, val)
    m = spec.get("music")
    if m is None:
        spec["music"] = copy.deepcopy(p["music"])
    elif isinstance(m, dict) and not m.get("file") and not m.get("mood"):
        spec["music"] = dict(copy.deepcopy(p["music"]), **m)
    sfx = spec.get("sfx")
    if sfx is None:
        spec["sfx"] = copy.deepcopy(p["sfx"])
    elif isinstance(sfx, dict):
        for k, val in p["sfx"].items():
            sfx.setdefault(k, val)
    scs = spec.get("scenes") or []
    if p.get("closerBeat") and len(scs) >= 2 and "pause" not in scs[-2] and "hold" not in scs[-2]:
        scs[-2]["pause"] = p["closerBeat"]
    jit = float(p.get("gapJitter") or 0)
    for sc in scs[:-2] if jit else []:  # uneven gaps between lines (people do not pause on a metronome), deterministic
        if isinstance(sc, dict) and "pause" not in sc and "hold" not in sc and sc.get("say"):
            u = int(hashlib.sha1(str(sc["say"]).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
            sc["pause"] = round(jit * u, 2)
    return spec
