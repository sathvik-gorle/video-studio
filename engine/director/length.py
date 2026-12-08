"""Length targets that converge: words from target seconds and the voice's real speaking rate, per-beat budgets, and
targeted expand/cut feedback (never padding).

Rates are MEASURED on rendered shorts in ~/VideoStudio/projects (timeline.json phrases vs total video length; Dec 2026):
words / total seconds, i.e. including scene gaps, holds and the end card, at the style's usual voice speed:

    duo 2.69 @1.08 (4 shorts) · 2.58 @1.10       inkstory 2.50 @1.10 · 2.57 @1.12      mathshort 2.60 @0.98
    ps2-hustle-parody 2.66 @1.08                  mockumentary 2.23 @1.08 (address holds) town-rule-story 2.28 @1.20

The old constants (INK 3.5 w/s, lowpoly 3.4-3.8) were speech-only rates, so targets came out ~35 % too long and real
outputs were then judged "short" (the 95-of-133-word ink story was in fact ~38 s for a 40 s target).
"""
import re

# style -> (total words per second, the speed it was measured at)
RATES = {"duo": (2.65, 1.08), "inkstory": (2.52, 1.11), "mathshort": (2.6, 0.98), "lowpoly": (2.6, 1.08),
         "mockumentary-cutscene": (2.3, 1.08), "town-rule-story": (2.35, 1.12), "default": (2.55, 1.08)}
MIN_RATIO = 0.85   # below this the result is flagged (never shipped silently)
MAX_RATIO = 1.18


def words(s):
    return re.findall(r"[A-Za-z0-9'’]+", str(s or ""))


def count(lines):
    return sum(len(words(x if isinstance(x, str) else x.get("say", ""))) for x in lines)


def rate(style, speed=None):
    r, at = RATES.get(style) or RATES["default"]
    if speed:
        r *= max(0.8, min(1.3, float(speed))) / at
    return r


def target_words(seconds, style, speed=None):
    return int(round(float(seconds) * rate(style, speed)))


def status(n_words, target):
    ratio = n_words / max(1, target)
    return {"words": n_words, "target": target, "ratio": round(ratio, 2), "ok": MIN_RATIO <= ratio <= MAX_RATIO,
            "flag": None if ratio >= MIN_RATIO else f"short: {n_words} words for a {target}-word target ({ratio:.0%})"}


def budget(beats, target, weights=None):
    """Split a word target over beats by weight (hook/button lines are short; explanation/escalation beats carry the words)."""
    w = [float((weights or {}).get(b, 1.0)) for b in beats]
    tot = sum(w) or 1
    return [max(3, int(round(target * x / tot))) for x in w]


def feedback(lines, beats, target, budgets, short_names=("hook", "snap", "button", "reaction")):
    """Targeted notes: which beats are thin (expand with a concrete detail) or fat (cut), instead of 'write more'."""
    have = count(lines)
    notes = []
    if have < MIN_RATIO * target:
        thin = sorted(((len(words(l if isinstance(l, str) else l.get("say", ""))) - b, i) for i, (l, b) in enumerate(zip(lines, budgets))
                       if beats[i] not in short_names), key=lambda x: x[0])
        need = target - have
        for gap, i in thin:
            if need <= 0 or gap >= 0:
                break
            add = min(-gap + 2, need)
            notes.append(f"line {i + 1} ({beats[i]}) is thin: add one concrete detail (about +{add} words), same job, same speaker")
            need -= add
        if not notes:
            notes.append(f"the script is {have} words for a {target}-word target: lengthen the explanation/escalation lines with concrete detail")
    elif have > MAX_RATIO * target:
        fat = sorted(((len(words(l if isinstance(l, str) else l.get("say", ""))) - b, i) for i, (l, b) in enumerate(zip(lines, budgets))), reverse=True)
        over = have - target
        for gap, i in fat:
            if over <= 0 or gap <= 0:
                break
            notes.append(f"line {i + 1} ({beats[i]}) is long: cut about {min(gap, over)} words, keep the key word last")
            over -= gap
    return notes
