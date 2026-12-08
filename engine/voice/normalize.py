"""Text normaliser for TTS: written text -> what a narrator says, with a map back to the written words.

`spoken(text, lexicon)` returns (say, words): `say` is the text to synthesize and `words` lists one entry per spoken
word: (spoken_word, display_index, ipa_or_None), where display_index is the index of the whitespace-separated word of `text`
(what captions show) it came from. So "$4.5M" (one display word) gives "four point five million dollars"
(five spoken words, all mapped to display word 0), and word timings from the model can be folded back onto captions.

Covers: cardinals, decimals, thousands separators, negatives, ordinals (1st, 22nd), years (1999, 2024), money
($, £, €, ¢ with k/M/B/million suffixes), percents, numeric dates (12/05/2026), month-name dates (March 3rd), times
(9:30 am), units (5km, 10 GB, 60fps, 3x), ranges (10-20), fractions (3/4), big-O and simple math (O(log n), n^2,
x ≤ y), code tokens (C++, C#, .js/.py, snake_case, camelCase), URLs/emails, acronyms vs initialisms (NASA vs FBI),
common abbreviations (e.g., vs., Dr.), symbols (&, @, #), and emoji (removed). Markup: `*word*` marks emphasis and
`[beat]` / `[pause]` / `[pause 0.4]` a pause; both are removed from `say` and reported separately by `markup()`.

The lexicon (see lexicon.py) is applied per display word before these rules: {"word": "respelling"} or
{"word": {"say": "...", "ipa": "..."}}.
"""
import re

VERSION = "norm-1"

ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
        "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
SCALES = [(10 ** 12, "trillion"), (10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand")]
ORD_IRREG = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth",
             "twelve": "twelfth"}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
MONTH_RE = "|".join(MONTHS + [m[:3] for m in MONTHS] + ["Sept"])

# all-caps words of 2-3 letters are spelled out (FBI, API) unless they are ordinary shouted words (WOW, NOW);
# longer all-caps words with a vowel are said as words (STOP, UNIX); _SAY_AS_WORD fixes the exceptions both ways
SHOUT_WORDS = set("""A AN AS AT BE BY DO GO HE IF IN IS IT ME MY NO OF ON OR SO TO UP US WE AND ARE BAD BIG BUT CAN DAY
DID END FOR GET GOT HAS HER HIM HIS HOT HOW ITS LET LOT MAN NEW NOT NOW OFF OLD ONE OUR OUT OWN PAY RUN SAY SEE SHE SIT
TEN THE TOO TOP TRY TWO USE WAS WAY WHO WHY WIN WON YES YET YOU ALL ANY ASK BOX BUY CAR CUT EAT EGG FAR FEW FUN GUY
HIT JOB KEY KID LAW LEG LIE LOW MAD MOM DAD OIL PUT RED SAD SET SIX SUN TAX WAR WOW YAY HEY UGH OOH AHA OOPS ZERO""".split())
_SAY_AS_WORD = {"NASA": "nasa", "NATO": "nato", "SCUBA": "scuba", "LASER": "laser", "RADAR": "radar", "UNESCO": "unesco",
                "UNICEF": "unicef", "FIFA": "fifa", "GIF": "gif", "JPEG": "jay peg", "PIN": "pin", "RAM": "ram", "ROM": "rom",
                "LAN": "lan", "WAN": "wan", "SIM": "sim", "OPEC": "opec", "NAFTA": "nafta", "COVID": "covid",
                "AIDS": "aids", "ASAP": "ay sap", "YOLO": "yolo", "FOMO": "fomo", "SWAT": "swat", "CAPTCHA": "captcha",
                "WIFI": "wifi", "IKEA": "ikea", "LEGO": "lego", "NIMBY": "nimby", "POTUS": "potus", "SCOTUS": "scotus",
                "OLED": "oh led", "ESPN": "E S P N", "AWOL": "a wall", "ZIP": "zip", "JSON": "jason", "SQL": "sequel",
                "GUI": "gooey", "SaaS": "sass", "LOL": "L O L", "GIFs": "gifs", "PhD": "P H D", "NASDAQ": "nasdaq",
                "FAANG": "fang", "MAGA": "maga", "DARPA": "darpa", "CERN": "sern", "SPAC": "spack", "ETA": "E T A",
                "WASM": "wazzum", "YAML": "yamel", "TOML": "tomel", "CRUD": "crud", "REST": "rest", "SIMD": "sim D",
                "NaN": "nan", "OAuth": "oh auth", "iOS": "eye O S", "macOS": "mac O S", "LaTeX": "lay tech",
                "PyTorch": "pie torch", "NumPy": "num pie", "SciPy": "sigh pie", "GitHub": "git hub", "README": "read me",
                "VS": "versus", "OK": "okay", "ok": "okay", "Ok": "okay"}
_LETTER = {c: c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}
UNITS = {"km": ("kilometer", "kilometers"), "m": ("meter", "meters"), "cm": ("centimeter", "centimeters"),
         "mm": ("millimeter", "millimeters"), "kg": ("kilogram", "kilograms"), "g": ("gram", "grams"),
         "mg": ("milligram", "milligrams"), "lb": ("pound", "pounds"), "lbs": ("pound", "pounds"), "oz": ("ounce", "ounces"),
         "mi": ("mile", "miles"), "ft": ("foot", "feet"), "in": None, "mph": ("mile per hour", "miles per hour"),
         "kph": ("kilometer per hour", "kilometers per hour"), "km/h": ("kilometer per hour", "kilometers per hour"),
         "s": ("second", "seconds"), "sec": ("second", "seconds"), "ms": ("millisecond", "milliseconds"),
         "min": ("minute", "minutes"), "h": ("hour", "hours"), "hr": ("hour", "hours"), "hrs": ("hour", "hours"),
         "kb": ("kilobyte", "kilobytes"), "KB": ("kilobyte", "kilobytes"), "MB": ("megabyte", "megabytes"),
         "GB": ("gigabyte", "gigabytes"), "TB": ("terabyte", "terabytes"), "Mb": ("megabit", "megabits"),
         "Gb": ("gigabit", "gigabits"), "Hz": ("hertz", "hertz"), "kHz": ("kilohertz", "kilohertz"),
         "MHz": ("megahertz", "megahertz"), "GHz": ("gigahertz", "gigahertz"), "W": ("watt", "watts"),
         "kW": ("kilowatt", "kilowatts"), "kWh": ("kilowatt hour", "kilowatt hours"), "V": ("volt", "volts"),
         "fps": ("frame per second", "frames per second"), "px": ("pixel", "pixels"), "x": ("times", "times"),
         "K": None, "k": None, "°C": ("degree Celsius", "degrees Celsius"), "°F": ("degree Fahrenheit", "degrees Fahrenheit"),
         "°": ("degree", "degrees"), "L": ("liter", "liters"), "ml": ("milliliter", "milliliters"), "mL": ("milliliter", "milliliters"),
         "B": None, "M": None, "bn": None, "yr": ("year", "years"), "yrs": ("year", "years"), "gal": ("gallon", "gallons")}
MULT = {"k": "thousand", "K": "thousand", "m": "million", "M": "million", "mm": "million", "b": "billion", "B": "billion",
        "bn": "billion", "t": "trillion", "T": "trillion", "thousand": "thousand", "million": "million",
        "billion": "billion", "trillion": "trillion"}
CURRENCY = {"$": ("dollar", "dollars", "cent", "cents"), "£": ("pound", "pounds", "penny", "pence"),
            "€": ("euro", "euros", "cent", "cents"), "¥": ("yen", "yen", "", ""), "₹": ("rupee", "rupees", "paisa", "paise")}
ABBREV = {"e.g.": "for example", "i.e.": "that is", "etc.": "et cetera", "vs.": "versus", "vs": "versus", "Dr.": "Doctor",
          "Mr.": "Mister", "Mrs.": "Missus", "Ms.": "Miz", "Prof.": "Professor", "Jr.": "Junior",
          "Sr.": "Senior", "approx.": "approximately", "Inc.": "Inc", "Ltd.": "Limited", "a.m.": "AM",
          "p.m.": "PM", "U.S.": "US", "U.K.": "UK", "Mt.": "Mount", "w/": "with", "w/o": "without"}
SYMBOLS = {"&": "and", "+": "plus", "=": "equals", "==": "equals", "≠": "is not equal to", "!=": "is not equal to",
           "<": "less than", ">": "greater than", "≤": "less than or equal to", "<=": "less than or equal to",
           "≥": "greater than or equal to", ">=": "greater than or equal to", "≈": "approximately", "~": "about",
           "×": "times", "÷": "divided by", "π": "pi", "∞": "infinity", "√": "square root of", "→": "to", "->": "to",
           "←": "from", "Δ": "delta", "∑": "sum of", "λ": "lambda", "θ": "theta", "μ": "mu", "σ": "sigma",
           "α": "alpha", "β": "beta", "%": "percent", "@": "at", "/": "slash", "±": "plus or minus", "°": "degrees"}
POW = {"2": "squared", "3": "cubed"}

_EMOJI = re.compile("[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF‍️⬀-⯿⌀-⏿]+")


# ----------------------------------------------------------------------------- number words
def cardinal(n):
    n = int(n)
    if n < 0:
        return "minus " + cardinal(-n)
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("" if n % 10 == 0 else " " + ONES[n % 10])
    if n < 1000:
        return ONES[n // 100] + " hundred" + ("" if n % 100 == 0 else " " + cardinal(n % 100))
    for v, name in SCALES:
        if n >= v:
            return cardinal(n // v) + " " + name + ("" if n % v == 0 else " " + cardinal(n % v))
    return str(n)


def ordinal(n):
    w = cardinal(n).split(" ")
    last = w[-1]
    if last in ORD_IRREG:
        last = ORD_IRREG[last]
    elif last.endswith("y"):
        last = last[:-1] + "ieth"
    else:
        last += "th"
    return " ".join(w[:-1] + [last])


def year(n):
    n = int(n)
    if 2000 <= n <= 2009:
        return "two thousand" + ("" if n == 2000 else " " + ONES[n - 2000])
    if n % 100 == 0 and 1100 <= n <= 1999:
        return cardinal(n // 100) + " hundred"
    if 1000 <= n <= 2099:
        hi, lo = divmod(n, 100)
        return cardinal(hi) + " " + ("oh " + ONES[lo] if lo < 10 else cardinal(lo))
    return cardinal(n)


def decimal(s):
    """'3.14' -> 'three point one four', '0.5' -> 'zero point five', '1,250' -> 'one thousand two hundred fifty'."""
    s = s.replace(",", "")
    neg = s.startswith("-")
    s = s.lstrip("-+")
    if "." in s:
        a, b = s.split(".", 1)
        out = (cardinal(int(a)) if a else "zero") + " point " + " ".join(ONES[int(c)] for c in b if c.isdigit())
    else:
        out = cardinal(int(s)) if s else ""
    return ("minus " if neg else "") + out


def digits(s):
    return " ".join("oh" if c == "0" else ONES[int(c)] for c in s if c.isdigit())


# ----------------------------------------------------------------------------- rules
NUM = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"


def _money(m):
    sym, num, mult = m.group("cur"), m.group("mnum"), m.group("mmult")
    one, many, sub1, subn = CURRENCY[sym]
    v = num.replace(",", "")
    if mult:
        return decimal(v) + " " + MULT[mult] + " " + many
    if "." in v:
        a, b = v.split(".", 1)
        a = int(a or 0)
        cents = int((b + "0")[:2]) if b else 0
        if a == 0 and cents and sub1:
            return cardinal(cents) + " " + (sub1 if cents == 1 else subn)
        if len(b) == 2 and sub1:
            return cardinal(a) + " " + (one if a == 1 else many) + (" and " + cardinal(cents) + " " + (sub1 if cents == 1 else subn) if cents else "")
        return decimal(v) + " " + many
    n = int(v)
    return cardinal(n) + " " + (one if n == 1 else many)


def _percent(m):
    return decimal(m.group("pnum")) + " percent"


def _ordinal(m):
    return ordinal(int(m.group("onum")))


def _date_mdy(m):
    mo, d, y = int(m.group("dm")), int(m.group("dd")), m.group("dy")
    if not (1 <= mo <= 12 and 1 <= d <= 31):
        return None
    yy = int(y) + (2000 if len(y) == 2 else 0)
    return MONTHS[mo - 1] + " " + ordinal(d) + ", " + year(yy)


def _month_day(m):
    mon = m.group("mon")
    full = next((x for x in MONTHS if x.lower().startswith(mon.lower()[:3])), mon)
    out = full + " " + ordinal(int(m.group("mday")))
    if m.group("myear"):
        out += ", " + year(int(m.group("myear")))
    return out


def _time(m):
    h, mi, ap = int(m.group("th")), m.group("tm"), m.group("tap")
    if h > 24:
        return None
    mi_i = int(mi)
    w = cardinal(h) + ("" if mi_i == 0 and ap else " o'clock" if mi_i == 0 else " oh " + ONES[mi_i] if mi_i < 10 else " " + cardinal(mi_i))
    if ap:
        w += " " + ("AM" if ap.lower().startswith("a") else "PM")
    return w


def _range(m):
    a, b = m.group("ra"), m.group("rb")
    if len(a) == 4 and len(b) == 4 and 1100 <= int(a) <= 2099:
        return year(int(a)) + " to " + year(int(b))
    return decimal(a) + " to " + decimal(b)


def _fraction(m):
    a, b = int(m.group("fa")), int(m.group("fb"))
    if b == 2:
        den = "half" if a == 1 else "halves"
    elif b == 4:
        den = "quarter" if a == 1 else "quarters"
    else:
        den = ordinal(b) + ("" if a == 1 else "s")
    return cardinal(a) + " " + den


def _bigo(m):
    return "O of " + _math(m.group("oarg"))


def _math(s):
    """Speak a small math/code expression: 'log n' 'n^2' 'n log n' '1' 'n*m' '2^n'."""
    s = s.strip()
    out = []
    for tok in re.findall(r"[A-Za-z_]+|\d+(?:\.\d+)?|\^|\*\*|[*+\-/()!,]", s):
        if tok in ("^", "**"):
            out.append("^")
        elif tok == "*":
            out.append("times")
        elif tok == "+":
            out.append("plus")
        elif tok == "-":
            out.append("minus")
        elif tok == "/":
            out.append("over")
        elif tok == "!":
            out.append("factorial")
        elif tok in "(),":
            continue
        elif tok[0].isdigit():
            out.append(decimal(tok))
        elif tok == "log":
            out.append("log")
        elif len(tok) == 1:
            out.append(tok.upper() if tok.isupper() else tok)
        else:
            out.append(tok)
    res = []
    for i, w in enumerate(out):
        if w == "^":
            continue
        if i and out[i - 1] == "^":
            res.append(POW.get(w.replace("two", "2").replace("three", "3"), None) or ("squared" if w == "two" else "cubed" if w == "three" else "to the " + w))
        else:
            res.append(w)
    return " ".join(res)


def _power(m):
    b, e = m.group("pb"), m.group("pe")
    base = decimal(b) if b[0].isdigit() else b
    return base + " " + (POW.get(e) or ("to the " + (ordinal(int(e)) if e.isdigit() else e)))


def _unit(m):
    num, u = m.group("unum"), m.group("unit")
    if u == "K" and num in ("4", "8") and not m.group("usp"):
        return decimal(num) + " K"
    if u in ("K", "k") and not m.group("usp"):
        return decimal(num) + " thousand"
    if u in ("M", "B", "bn") and not m.group("usp"):
        return decimal(num) + " " + MULT.get(u, "")
    spec = UNITS.get(u)
    if not spec or (m.group("usp") and len(u) == 1 and u not in "x°"):
        return decimal(num) + " " + u
    sing = num.replace(",", "") in ("1", "1.0")
    return decimal(num) + " " + (spec[0] if sing else spec[1])


def _url(m):
    u = re.sub(r"^https?://", "", m.group(0)).rstrip("/")
    u = re.sub(r"^www\.", "", u)
    parts = re.split(r"([./@_-])", u)
    names = {".": "dot", "/": "slash", "@": "at", "_": "underscore", "-": "dash"}
    return " ".join(names.get(p, _code_word(p)) for p in parts if p)


def _code_word(w):
    if w.lower() in ("com", "org", "net", "io", "dev", "ai"):
        return {"io": "I O", "ai": "A I"}.get(w.lower(), w.lower())
    return w


def _ext(m):
    name, ext = m.group("fname"), m.group("fext")
    ex = {"js": "J S", "ts": "T S", "py": "P Y", "md": "M D", "sh": "S H", "css": "C S S", "html": "H T M L", "json": "jason",
          "txt": "text", "csv": "C S V", "pdf": "P D F", "png": "P N G", "jpg": "J peg", "mp4": "M P four", "rs": "R S",
          "go": "go", "cpp": "C P P", "yaml": "yamel", "yml": "yamel", "toml": "tomel", "exe": "exe", "zip": "zip"}.get(ext.lower(), ext)
    return (_ident(name) + " " if name else "") + "dot " + ex


def _ident(w):
    """snake_case / camelCase / kebab-case identifiers -> words."""
    w = w.replace("_", " ").replace("-", " ")
    w = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", w)
    return " ".join(_word(x) for x in w.split())


def _word(w):
    """One alphabetic token: acronym/initialism handling."""
    if w in _SAY_AS_WORD:
        return _SAY_AS_WORD[w]
    core = w[:-1] if w.endswith("s") and w[:-1].isupper() and len(w) > 2 else w
    plural = core != w
    if core in _SAY_AS_WORD:
        return _SAY_AS_WORD[core] + ("s" if plural else "")
    if core.isupper() and core.isalpha() and len(core) >= 2:
        if core in SHOUT_WORDS or (len(core) >= 4 and re.search(r"[AEIOU]", core)):
            return w.lower()
    return w


LETTER_IPA = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", ["eɪ", "biː", "siː", "diː", "iː", "ɛf", "dʒiː", "eɪtʃ", "aɪ", "dʒeɪ", "keɪ",
                  "ɛl", "ɛm", "ɛn", "oʊ", "piː", "kjuː", "ɑːɹ", "ɛs", "tiː", "juː", "viː", "dʌbəljuː", "ɛks", "waɪ", "ziː"]))


def initialism_ipa(w):
    """IPA for a spelled-out initialism ('FBI' -> ˌɛfˌbiːˈaɪ, 'APIs' -> ...z), else None. Secondary stress on every letter
    but the last, as a narrator says it; a final lowercase s is the plural."""
    core, plural = (w[:-1], True) if len(w) > 2 and w.endswith("s") and w[:-1].isupper() else (w, False)
    if core.endswith("'") or not (core.isalpha() and core.isupper() and 2 <= len(core) <= 6):
        return None
    if core in SHOUT_WORDS or core in _SAY_AS_WORD or (len(core) >= 4 and re.search(r"[AEIOU]", core)):
        return None
    def stressed(c, mark):  # the mark goes before the letter's vowel ("pˌiː", not "ˌpiː"), as espeak writes it
        ipa = LETTER_IPA[c]
        i = next((k for k, ch in enumerate(ipa) if ch in "aeiouɑɛɪʊʌəɚɜɔæ"), 0)
        return ipa[:i] + mark + ipa[i:]
    return "".join(stressed(c, "ˌ") for c in core[:-1]) + stressed(core[-1], "ˈ") + ("z" if plural else "")


RULES = [
    ("url", r"(?:https?://|www\.)[^\s]*[^\s.,;:!?)]|[\w.+-]+@[\w-]+(?:\.[\w-]+)+|\b[\w-]+\.(?:com|org|net|io|dev|ai|edu|gov)(?:/[^\s]*)?\b", _url),
    ("bigo", r"\b[OΘΩo]\((?P<oarg>[^()]*(?:\([^()]*\))?[^()]*)\)", _bigo),
    ("cplus", r"\bC\+\+|\bC#|\bF#|\.NET\b", lambda m: {"C++": "C plus plus", "C#": "C sharp", "F#": "F sharp", ".NET": "dot net"}[m.group(0)]),
    ("dmy", r"\b(?P<dm>\d{1,2})/(?P<dd>\d{1,2})/(?P<dy>\d{4}|\d{2})\b", _date_mdy),
    ("mday", r"\b(?P<mon>" + MONTH_RE + r")\.? (?P<mday>\d{1,2})(?:st|nd|rd|th)?\b(?:,? (?P<myear>\d{4})\b)?", _month_day),
    ("time", r"\b(?P<th>\d{1,2}):(?P<tm>\d{2})(?:\s?(?P<tap>[aApP]\.?[mM]\.?))?(?![\d])", _time),
    ("money", r"(?P<cur>[$£€¥₹])(?P<mnum>" + NUM + r")(?:\s?(?P<mmult>thousand|million|billion|trillion|bn|[kKmMbBtT])\b)?", _money),
    ("percent", r"(?P<pnum>-?(?:" + NUM + r"))\s?%", _percent),
    ("ordinal", r"\b(?P<onum>\d+)(?:st|nd|rd|th)\b", _ordinal),
    ("power", r"\b(?P<pb>[A-Za-z]|\d+)\^(?P<pe>\d+|[A-Za-z])\b", _power),
    ("frac", r"(?<![\d/])\b(?P<fa>[1-9])/(?P<fb>[2-9]|1[0-2])\b(?![/\d])", _fraction),
    ("range", r"\b(?P<ra>\d+(?:\.\d+)?)[-–](?P<rb>\d+(?:\.\d+)?)\b(?!%)", _range),
    ("version", r"\b[vV](?P<ver>\d+(?:\.\d+)+)\b|\b(?<=[Vv]ersion )(?P<ver2>\d+\.\d+(?:\.\d+)*)\b",
     lambda m: ("version " if m.group("ver") else "") + " point ".join(cardinal(int(x)) for x in (m.group("ver") or m.group("ver2")).split("."))),
    ("unit", r"(?P<unum>" + NUM + r")(?P<usp>\s?)(?P<unit>km/h|°C|°F|kWh|kHz|MHz|GHz|fps|mph|kph|lbs|hrs|yrs|sec|min|gal|kg|km|cm|mm|mg|ms|lb|oz|mi|ft|hr|KB|kb|MB|GB|TB|Mb|Gb|Hz|kW|mL|ml|yr|px|bn|[xKkMBWVgmsLh°])(?![A-Za-z])", _unit),
    ("ext", r"\b(?P<fname>[A-Za-z_][\w-]*)?\.(?P<fext>js|ts|py|md|sh|css|html|json|txt|csv|pdf|png|jpg|mp4|rs|cpp|yaml|yml|toml|exe|zip)\b", _ext),
    ("year", r"(?<![\d,.$£€])\b(?P<yr>1[1-9]\d\d|20\d\d)\b(?![\d%]|[.,]\d)", lambda m: year(int(m.group("yr")))),
    ("num", r"(?<![\w.])-?(?:" + NUM + r")(?![\w])", lambda m: decimal(m.group(0))),
    ("hashtag", r"#(?P<tag>\d+|[A-Za-z]\w*)", lambda m: "number " + decimal(m.group("tag")) if m.group("tag").isdigit() else "hashtag " + _ident(m.group("tag"))),
    ("abbrev", r"(?<!\w)(?:" + "|".join(re.escape(k) for k in sorted(ABBREV, key=len, reverse=True)) + r")(?!\w)", lambda m: ABBREV[m.group(0)]),
    ("ident", r"\b[a-z]+(?:_[a-z0-9]+)+\b|\b[a-z]+(?:[A-Z][a-z0-9]+)+\b", lambda m: _ident(m.group(0))),
    ("word", r"\b[A-Za-z][A-Za-z']*\b", lambda m: _word(m.group(0))),
    ("sym", r"==|!=|<=|>=|->|[&=≠<>≤≥≈~×÷π∞√→←Δ∑λθμσαβ±@+]", lambda m: SYMBOLS[m.group(0)]),
    ("dash", r"\s[—–-]\s|—", lambda m: ", "),
]
_RX = re.compile("|".join(f"(?P<R_{n}>{p})" for n, p, _ in RULES))
_FN = {n: f for n, _, f in RULES}

# Inline vocal tags in angle brackets (the convention natural TTS models use): never shown in captions. Engines that
# cannot voice them (Kokoro, Phonon) turn them into real silence of these lengths; an engine that can voice them
# gets them back via vocal_tags(). <pause 2> = any number of seconds.
VOCAL_PAUSE = {"short pause": 0.5, "long pause": 1.2, "breath": 0.3, "sigh": 0.45, "chuckle": 0.3, "laugh": 0.4}
MARK_RX = re.compile(r"\[(?:beat|pause)(?:\s+(?P<sec>\d*\.?\d+)s?)?\]|\*(?P<emph>[^*\s][^*]*?)\*"
                     r"|<(?:pause\s+(?P<tsec>\d*\.?\d+)s?|(?P<tag>short pause|long pause|breath|sigh|chuckle|laugh))>")


def vocal_tags(text):
    """[(display_word_index_before_which, tag)] for the angle-bracket vocal tags in `text`."""
    out, n = [], 0
    pos = 0
    for m in MARK_RX.finditer(text):
        n += len(text[pos:m.start()].split())
        pos = m.end()
        if m.group("tag") or m.group("tsec"):
            out.append((n, m.group("tag") or f"pause {m.group('tsec')}"))
        elif m.group("emph") is not None:
            n += len(m.group("emph").split())
    return out


def markup(text):
    """(clean display text, pauses {display_word_index_before_which: seconds}, emphasis {display_word_index}).
    [beat] / [pause s] and the vocal tags <short pause> <long pause> <pause s> <breath> <sigh> <chuckle> <laugh>
    become pauses (VOCAL_PAUSE); captions get the text without any of them."""
    pauses, emph, out, pos = {}, set(), [], 0
    for m in MARK_RX.finditer(text):
        out.append(text[pos:m.start()])
        pre = "".join(out)
        n_before = len(pre.split())
        if m.group("emph") is not None:
            words = m.group("emph").split()
            emph.update(range(n_before if pre.endswith((" ", "")) or not pre else n_before - 1, n_before + len(words)))
            out.append(m.group("emph"))
        elif m.group("tag"):
            pauses[n_before] = max(pauses.get(n_before, 0), VOCAL_PAUSE[m.group("tag")])
        elif m.group("tsec"):
            pauses[n_before] = max(pauses.get(n_before, 0), float(m.group("tsec")))
        else:
            pauses[n_before] = max(pauses.get(n_before, 0), float(m.group("sec") or 0.6))
        pos = m.end()
    out.append(text[pos:])
    clean = re.sub(r"\s+", " ", "".join(out)).strip()
    return clean, pauses, emph


def spoken(text, lexicon=None):
    """(say, [(spoken_word, display_index)]). `text` should be markup-free (see markup())."""
    lexicon = lexicon or {}
    text = _EMOJI.sub("", text or "")
    text = text.replace("’", "'").replace("“", '"').replace("”", '"').replace("…", "...")
    disp = [(m.start(), m.end()) for m in re.finditer(r"\S+", text)]

    def didx(pos):
        for i, (a, b) in enumerate(disp):
            if pos < b:
                return i
        return max(0, len(disp) - 1)
    pieces = []  # (spoken text, source start)
    # lexicon first: whole display words (punctuation stripped) that are in the lexicon
    lex_spans = []
    if lexicon:
        for i, (a, b) in enumerate(disp):
            w = text[a:b]
            core = w.strip(".,;:!?\"'()[]")
            if not core:
                continue
            hit = lexicon.get(core) or lexicon.get(core.lower())
            if hit is not None:
                s = a + w.find(core)
                lex_spans.append((s, s + len(core), hit))
        for key, hit in lexicon.items():  # multi-word entries ("New York": ...) match anywhere, whole words
            if " " in key:
                for m in re.finditer(r"(?<!\w)" + re.escape(key) + r"(?!\w)", text):
                    lex_spans.append((m.start(), m.end(), hit))
        lex_spans.sort(key=lambda x: (x[0], -x[1]))
        keep, end = [], -1
        for x in lex_spans:
            if x[0] >= end:
                keep.append(x); end = x[1]
        lex_spans = keep
    pos = 0
    for s, e, hit in lex_spans + [(len(text), len(text), None)]:
        pieces += _apply_rules(text[pos:s], pos)
        if hit is not None:
            say = hit.get("say") if isinstance(hit, dict) else hit
            pieces.append(((say or text[s:e]), s, e, hit.get("ipa") if isinstance(hit, dict) else None))
        pos = e

    def wordsof(sp):
        return [re.sub(r"[^\w']", "", w) for w in sp.split() if re.search(r"[A-Za-z0-9']", w)]
    words, say_parts = [], []
    for sp, a, b, ipa in pieces:
        say_parts.append(sp)
        ws = wordsof(sp)
        lo, hi = didx(a), didx(max(a, b - 1))
        if hi == lo or not ws:
            words += [(w, lo, ipa or initialism_ipa(w)) for w in ws]
            continue
        # one rule match spanning several written words ("March 3rd, 2024", "9:30 am"): say each written word on its
        # own; if that gives the same words, map them one to one, else spread the spoken words evenly
        per = [wordsof("".join(x[0] for x in _apply_rules(text[disp[i][0]:disp[i][1]], 0))) for i in range(lo, hi + 1)]
        if sum(len(x) for x in per) == len(ws):
            k = 0
            for j, x in enumerate(per):
                words += [(w, lo + j, ipa or initialism_ipa(w)) for w in ws[k:k + len(x)]]
                k += len(x)
        else:
            n = hi - lo + 1
            words += [(w, lo + min(n - 1, q * n // len(ws)), ipa or initialism_ipa(w)) for q, w in enumerate(ws)]
    say = re.sub(r"\s+", " ", "".join(say_parts)).strip()
    say = re.sub(r"\s+([,.;:!?])", r"\1", say)
    say = re.sub(r"([,;:])(?:\s*[,;:])+", r"\1", say)
    return say, words


def _apply_rules(seg, base):
    out, pos = [], 0
    for m in _RX.finditer(seg):
        name = next(k[2:] for k, v in m.groupdict().items() if k.startswith("R_") and v is not None)
        rep = _FN[name](m)
        if rep is None:
            continue
        if m.start() > pos:
            out.append((seg[pos:m.start()], base + pos, base + m.start(), None))
        pad = "" if name == "dash" or rep == m.group(0) else " "
        out.append((pad + rep + pad, base + m.start(), base + m.end(), None))
        pos = m.end()
    if pos < len(seg):
        out.append((seg[pos:], base + pos, base + len(seg), None))
    return out


def say_text(text, lexicon=None):
    return spoken(markup(text)[0], lexicon)[0]
