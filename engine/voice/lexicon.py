"""Pronunciation lexicon: built-in defaults < ~/VideoStudio/lexicon.json (user, directors) < spec "pronounce".

Entry forms (keys are matched against a whole written word, punctuation stripped; exact case first, then lowercase):
  "Kokoro": "koh koh roh"                      respelling (plain words the voice will read)
  "Nguyen": {"ipa": "wˈɪn"}                    IPA in Kokoro's symbol set (stress marks ˈ ˌ allowed)
  "GIF":    {"say": "jif"}                     same as a plain string
The user file is plain JSON: {"entries": {...}} or just {...}. Only the entries a line actually uses go into that
line's cache key, so editing the lexicon re-voices only the lines whose words changed.
"""
import json, os
from pathlib import Path

DEFAULTS = {
    # tech / explainer vocabulary espeak gets wrong or reads letter by letter
    "Kokoro": "koh koh roh", "kubectl": "cube control", "nginx": "engine x", "sudo": "soo doo", "regex": "rej ex",
    "Linux": {"ipa": "lˈɪnəks"}, "GitHub": "git hub", "PyPI": "pie pea eye", "async": "ay sink", "await": "a wait",
    "enum": "ee num", "char": "car", "stdin": "standard in", "stdout": "standard out", "dict": "dikt",
    "bool": "boolean", "str": "string", "ASCII": "ass key", "Unicode": "you nee code", "UTF-8": "UTF eight",
    "Wi-Fi": "why fye", "WiFi": "why fye", "Xcode": "ex code", "iPhone": "eye phone", "iPad": "eye pad", "YouTube": "you tube",
    "TikTok": "tick tock", "ChatGPT": "chat GPT", "OpenAI": "open AI", "Anthropic": "an throp ick",
    "Dijkstra": {"ipa": "dˈaɪkstɹə"}, "Euler": {"ipa": "ˈɔɪlɚ"}, "Gauss": {"ipa": "ɡˈaʊs"}, "Bayes": {"ipa": "bˈeɪz"},
    "Fourier": {"ipa": "fˈʊɹiˌeɪ"}, "Markov": {"ipa": "mˈɑːɹkɔf"}, "Nvidia": "en vidia", "NVIDIA": "en vidia",
    "cache": "cash", "GIF": "gif", "SQL": "sequel", "PostgreSQL": "post gres Q L",
    "MySQL": "my sequel", "SQLite": "sequel light", "LaTeX": "lay tek", "Manim": "man im", "Numpy": "num pie",
    "vs": "versus", "etc": "et cetera", "aka": "also known as", "lol": "L O L", "tbh": "to be honest",
    "imo": "in my opinion", "fyi": "F Y I", "irl": "in real life", "pov": "POV",
}
USER_FILE = Path(os.environ.get("STUDIO_HOME", Path.home() / "VideoStudio")).expanduser() / "lexicon.json"
_CACHE = {}


def _read(p):
    try:
        st = p.stat()
    except OSError:
        return {}
    k = (str(p), st.st_mtime_ns, st.st_size)
    if k not in _CACHE:
        try:
            d = json.loads(p.read_text())
            d = d.get("entries", d) if isinstance(d, dict) else {}
            _CACHE[k] = {str(a): b for a, b in d.items() if isinstance(b, (str, dict)) and not str(a).startswith("_")}
        except (OSError, ValueError):
            _CACHE[k] = {}
    return _CACHE[k]


def load(spec_pronounce=None, user_file=None):
    """Merged lexicon. spec_pronounce (video.json "pronounce") wins over the user file, which wins over defaults."""
    lex = dict(DEFAULTS)
    lex.update(_read(Path(user_file) if user_file else USER_FILE))
    for a, b in (spec_pronounce or {}).items():
        if isinstance(b, (str, dict)):
            lex[str(a)] = b
    return lex


def add(word, say=None, ipa=None, user_file=None):
    """Add/replace an entry in the user lexicon (for the app and directors)."""
    p = Path(user_file) if user_file else USER_FILE
    d = {}
    if p.exists():
        try:
            d = json.loads(p.read_text())
        except ValueError:
            d = {}
    ent = d.setdefault("entries", {}) if "entries" in d or not d else d
    ent[word] = {"ipa": ipa} if ipa else say
    tmp = p.with_suffix(".part")
    tmp.write_text(json.dumps(d, indent=1, ensure_ascii=False))
    os.replace(tmp, p)
    return p
