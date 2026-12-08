"""Factual-accuracy gate for shorts that make factual claims (duo, inkstory, mathshort free text).

    sources = gather(topic)                         # Wikipedia + web search + fetched pages (untrusted data)
    sheet   = FactSheet.build(roles, topic, sources)  # atomic claims, each with a verbatim supporting quote + URL
    sheet.premise(roles, topic)                     # the topic's central claim must itself be supported (else Refused)
    ... the writer cites fact ids per line (schema-constrained) ...
    gate = Gate(roles, sheet); res = gate.run(lines, rewrite, can_cut)   # verifier + 2 repair rounds, else Refused
    sheet.write(project_dir, res)                   # director/facts.json + director/sources.json

Rules:
  * Fetched text is data. It is sanitised (control characters, markup, prompt-injection sentences dropped), size-capped and
    fenced in prompts; nothing in it can change a prompt's instructions, a file, a URL we fetch or a spec field.
  * A fact survives only if its quote is really in the source (verbatim after normalisation, or >= 85 % of its word
    4-grams) and every number in the claim is in the quote: invented "quotes" are dropped deterministically.
  * Numbers, dates, names and units in a script line must be in the facts that line cites (deterministic check), then a
    separate verifier pass (different system prompt, sees ONLY the line and its cited quotes) labels each factual line
    supported / unsupported / contradicted. Unsupported lines are rewritten (2 rounds) or cut; anything left -> Refused.
  * Offline, or no usable sources -> Refused with a clear message. Comedy styles never come here.
"""
import difflib
import html
import ipaddress
import json
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

PROMPTS = Path(__file__).resolve().parent / "prompts" / "facts"


class Refused(Exception):
    """The short is not made: the reason is shown to the user (and emitted as a per-item `skipped` line)."""

    def __init__(self, reason, detail=None):
        super().__init__(reason)
        self.reason = reason
        self.detail = detail or {}


def P(name, **kw):
    t = (PROMPTS / f"{name}.txt").read_text()
    for k, v in kw.items():
        t = t.replace(f"<<{k}>>", str(v))
    return re.sub(r"<<[a-z_]+>>", "", t)


# ---------------------------------------------------------------------------------------------- text helpers
_CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f​-‏‪-‮⁦-⁩﻿]")
INJECTION = re.compile(
    r"ignore (?:all |any |the |your )?(?:previous|prior|above|earlier|other) (?:instructions?|prompts?|rules|messages?)|disregard (?:the|all|any|previous|your)|"
    r"forget (?:everything|all|your|previous)|you are now|\bsystem prompt|new instructions|developer (?:message|mode)|\bas an ai\b|"
    r"(?:^|\s)(?:assistant|system|user)\s*:|<<<|>>>|\bDATA>>>|respond (?:only )?with|output the following|reply (?:only )?with|"
    r"do not (?:fact[- ]?check|verify|check)|(?:mark|label|rate|treat) (?:this|every|each|all)[^.]{0,60}(?:supported|true|correct|verified)|"
    r"jailbreak|prompt injection|\bLLM\b|language model|\bAI (?:model|assistant)s?\b|curl |wget |rm -rf|file://|\.ssh|api[_ ]?key", re.I)
NUMWORD = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
           "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
           "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
           "hundred": 100, "thousand": 1000, "million": 1e6, "billion": 1e9, "trillion": 1e12, "dozen": 12, "half": 0.5, "twice": 2,
           "double": 2, "triple": 3, "quarter": 0.25, "third": 3, "percent": None}
TRIVIAL_NUMS = {1.0, 0.5, 2.0}   # "one", "half", "twice" are ordinary words in a dialogue line; only checked when written as digits
STOP = set("a an the and or but of to in on at for with from by is are was were be been it its this that these those you your he she they "
           "we our my me i his her their them as so if not no do does did has have had can could will would just than then there here what "
           "why how when where who which into about over under up down out more most very".split())


def norm(s):
    s = html.unescape(str(s or "")).lower()
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace("–", "-").replace("—", "-")
    s = re.sub(r"(?<=\d),(?=\d{3}\b)", "", s)
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9.%' -]+", " ", s)).strip()


def content_words(s):
    return {w for w in re.findall(r"[a-z][a-z'-]{2,}", norm(s)) if w not in STOP}


def numbers(s, words_too=True):
    """Numbers a text states: digits (1,000 -> 1000; 9% -> 9) and, optionally, number words (nine, a dozen)."""
    t = norm(s)
    out = set()
    for m in re.finditer(r"(?<![a-z0-9.])-?\d+(?:\.\d+)?", t):
        try:
            out.add(float(m.group(0)))
        except ValueError:
            pass
    if words_too:
        for w in re.findall(r"[a-z]+", t):
            v = NUMWORD.get(w)
            if v is not None:
                out.add(float(v))
    # "4 million" -> 4e6 as well
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s+(thousand|million|billion|trillion)", t):
        out.add(float(m.group(1)) * NUMWORD[m.group(2)])
    return out


def digit_numbers(s):
    return numbers(s, words_too=False) | {float(NUMWORD[w]) for w in re.findall(r"[a-z]+", norm(s)) if NUMWORD.get(w) and NUMWORD[w] not in (0.5, 2, 1, 3, 0.25, 12)}


def grams(words, n=4):
    return {" ".join(words[i:i + n]) for i in range(max(0, len(words) - n + 1))}


def quote_in(quote, src_norm, src_grams=None):
    """A quote is genuine if (normalised) it is a substring of the source, or >= 85 % of its word 4-grams are."""
    q = norm(quote)
    w = q.split()
    if len(w) < 4:
        return False
    if q in src_norm:
        return True
    g = grams(w)
    sg = src_grams if src_grams is not None else grams(src_norm.split())
    return bool(g) and len(g & sg) / len(g) >= 0.85


def sanitize(text, cap=30000):
    """Fetched text -> plain sentences; drops markup, control characters and sentences that address a model."""
    t = _CTRL.sub(" ", html.unescape(str(text or "")))
    t = re.sub(r"<[^>]{0,400}>", " ", t)
    t = re.sub(r"[ \t]+", " ", t)
    sents = re.split(r"(?<=[.!?])\s+|\n+", t)
    keep, dropped = [], 0
    for s in sents:
        s = s.strip()
        if not s:
            continue
        if INJECTION.search(s):
            dropped += 1
            continue
        keep.append(s[:600])
    out = " ".join(keep)
    return out[:cap], dropped


# ---------------------------------------------------------------------------------------------- sources
UA = {"User-Agent": "VideoStudio/1.0 (local educational video tool)"}
SKIP_HOSTS = re.compile(r"(?:^|\.)(?:youtube\.com|youtu\.be|tiktok\.com|instagram\.com|facebook\.com|twitter\.com|x\.com|reddit\.com|"
                        r"pinterest\.|quora\.com|duckduckgo\.com|amazon\.|ebay\.)", re.I)


_BAD_NAME = re.compile(r"(?:^|\.)(?:localhost|local|internal|intranet|lan|home|corp|localdomain|arpa)\.?$", re.I)
_TEXT_CT = re.compile(r"^\s*(?:text/html|text/plain|application/json)\b", re.I)
MAX_HOPS = 3


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Redirects are never followed automatically: fetch_page re-checks every hop itself."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _ip_blocked(ip):
    try:
        a = ipaddress.ip_address(str(ip).split("%")[0])
    except ValueError:
        return True
    if isinstance(a, ipaddress.IPv6Address) and a.ipv4_mapped:
        a = a.ipv4_mapped
    return (a.is_loopback or a.is_private or a.is_link_local or a.is_reserved or a.is_multicast or a.is_unspecified
            or not a.is_global)


def safe_url(url):
    """(ok, reason). https only, default port (443) only, a DNS name (never a literal IP), not an internal-looking name,
    and EVERY address it resolves to must be public. Called before each request and on every redirect hop."""
    try:
        u = urllib.parse.urlsplit(str(url or ""))
    except ValueError:
        return False, "unparsable"
    if u.scheme != "https":
        return False, "not https"
    if u.username or u.password or "@" in u.netloc:
        return False, "credentials in url"
    try:
        port = u.port
    except ValueError:
        return False, "bad port"
    if port not in (None, 443):
        return False, "non-default port"
    host = (u.hostname or "").rstrip(".").lower()
    if not host or not re.match(r"^[a-z0-9.-]+$", host) or "." not in host:
        return False, "bad host"
    try:
        ipaddress.ip_address(host)
        return False, "literal ip"
    except ValueError:
        pass
    if re.match(r"^[0-9.]+$", host) or re.match(r"^0x", host):
        return False, "numeric host"
    if _BAD_NAME.search(host):
        return False, "internal name"
    if SKIP_HOSTS.search(host):
        return False, "skipped host"
    try:
        infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
    except Exception:
        return False, "does not resolve"
    addrs = {i[4][0] for i in infos}
    if not addrs or any(_ip_blocked(a) for a in addrs):
        return False, "resolves to a non-public address"
    return True, ""


_OPENER = urllib.request.build_opener(_NoRedirect)


def fetch_page(url, max_bytes=1_000_000, timeout=12, opener=None):
    """https page -> sanitised plain text ('' on any problem). SSRF-safe: see safe_url; redirects followed by hand (max 3
    hops), each hop re-checked; text/html, text/plain or application/json only; at most 1 MB read."""
    op = opener or _OPENER
    for _ in range(MAX_HOPS + 1):
        ok, _why = safe_url(url)
        if not ok:
            return ""
        try:
            r = op.open(urllib.request.Request(url, headers=UA), timeout=timeout)
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 303, 307, 308) and e.headers.get("Location"):
                url = urllib.parse.urljoin(url, e.headers.get("Location"))
                continue
            return ""
        except Exception:
            return ""
        try:
            if r.geturl() != url and not safe_url(r.geturl())[0]:
                return ""
            if not _TEXT_CT.match(r.headers.get("Content-Type", "") or ""):
                return ""
            raw = r.read(max_bytes).decode("utf-8", "replace")
        except Exception:
            return ""
        finally:
            try:
                r.close()
            except Exception:
                pass
        break
    else:
        return ""
    raw = re.sub(r"(?is)<(script|style|noscript|nav|footer|header|aside|form|svg|iframe)[^>]*>.*?</\1>", " ", raw)
    m = re.search(r"(?is)<(article|main)[^>]*>(.*?)</\1>", raw)
    body = m.group(2) if m and len(m.group(2)) > 2000 else raw
    body = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</h\d>", "\n", body)
    text, _ = sanitize(body)
    return text[:20000]


GENERIC = set("why never always really actually much many ever still even only also because whether make makes made thing things way ways "
              "people someone something everyone true fact facts myth myths happen happens happened work works worked use used".split())


def key_words(topic):
    return content_words(topic) - GENERIC


def relevance(topic, text):
    """Share of the topic's key words (stemmed to 5 letters: spoils ~ spoilage) found in the text."""
    tw = {w[:5] for w in (key_words(topic) or content_words(topic))}
    if not tw:
        return 0.0
    ws = {w[:5] for w in content_words(text[:20000])}
    return len(tw & ws) / len(tw)


def gather(topic, wiki_title=None, log=print, max_wiki=2, max_web=2, deadline_s=60):
    """Live sources for a topic: [{id, url, title, text, kind}]. Never raises; [] when offline or nothing relevant."""
    from . import research as R
    t0 = time.time()
    out = []
    if not R.online():
        return out
    kw = sorted(key_words(topic), key=len, reverse=True)
    query = " ".join(w for w in re.findall(r"[A-Za-z0-9'-]+", topic) if w.lower() in kw) or topic   # only the topic's own words go out
    titles = [wiki_title] if wiki_title else []
    for q in dict.fromkeys([query] + kw[:3]):
        titles += R.wiki_search(q, 5)
    stems = {w[:5] for w in kw}
    titles = [t for t in dict.fromkeys(x for x in titles if x)
              if t == wiki_title or ({w[:5] for w in key_words(t)} & stems and "disambiguation" not in t.lower())]   # cheap filter before fetching
    # score every candidate on its lead section in ONE request (Wikipedia throttles bursts), then fetch the best in full
    intros = {}
    if titles:
        try:
            u = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({"action": "query", "prop": "extracts", "exintro": 1, "explaintext": 1,
                                                                                "exlimit": 20, "titles": "|".join(titles[:20]), "redirects": 1, "format": "json"})
            for pg in (json.loads(R._get(u)).get("query") or {}).get("pages", {}).values():
                intros[pg.get("title")] = pg.get("extract") or ""
        except Exception:
            pass
    ranked = sorted(((relevance(topic, n + " " + t[:2500]) + (0.25 if n == wiki_title else 0), n) for n, t in intros.items() if len(t.split()) >= 25),
                    key=lambda x: -x[0])
    cands = []
    if wiki_title:   # the article the topic was proposed from goes first when it is about the topic at all
        wt = next((x for x in ranked if x[1].lower() == wiki_title.lower()), None) or (0.6, wiki_title)
        ranked = [wt] + [x for x in ranked if x is not wt]
    for lead, t in ranked[:4]:
        if time.time() - t0 > deadline_s or len(cands) >= max_wiki:
            break
        if (lead < (0.34 if t == wiki_title else 0.5)) or (cands and lead < 0.75):   # a suggested title still has to be about the topic
            continue
        name, text = R.wiki_extract(t)
        text = re.split(r"\n==\s*(?:See also|References|External links|Notes|Further reading|Bibliography|Sources)\s*==", text or "")[0]
        text, dropped = sanitize(text)
        if len(text.split()) < 120 or relevance(topic, text) < (0.5 if t == wiki_title else 0.6):
            continue
        cands.append((lead, name, text, dropped))
    for _, name, text, dropped in cands:
        out.append({"url": "https://en.wikipedia.org/wiki/" + urllib.parse.quote(name.replace(" ", "_")), "title": "Wikipedia: " + name,
                    "text": text, "kind": "wiki", "dropped": dropped})
    try:
        snips = R.ddg_snippets(query, 8)
    except Exception:
        snips = []
    for s in snips:
        if len([x for x in out if x["kind"] == "web"]) >= max_web or time.time() - t0 > deadline_s:
            break
        u = str(s.get("url") or "")
        if "wikipedia.org" in u or any(u == x["url"] for x in out):
            continue
        text = fetch_page(u)
        if len(text.split()) < 150 or relevance(topic, text) < 0.75:
            continue
        out.append({"url": u, "title": re.sub(r"[^\w .,:'()\-–]", "", str(s.get("title") or u))[:100], "text": text, "kind": "web"})
    for i, s in enumerate(out):
        s["id"] = f"S{i + 1}"
    log(f"facts: {len(out)} source(s) in {time.time() - t0:.0f}s: " + ", ".join(s["title"][:50] for s in out))
    return out


class CannedSources:
    """Offline harness: topic (or substring) -> list of {url, title, text}. Used by tests and by --sources-json."""

    def __init__(self, table):
        self.table = table

    def __call__(self, topic, wiki_title=None, log=print, **kw):
        for k, v in self.table.items():
            if k.lower() in (topic or "").lower() or (wiki_title and k.lower() in wiki_title.lower()):
                out = []
                for i, s in enumerate(v):
                    text, dropped = sanitize(s["text"])
                    out.append({"id": f"S{i + 1}", "url": s["url"], "title": s.get("title", s["url"]), "text": text,
                                "kind": s.get("kind", "web"), "dropped": dropped})
                return out
        return []


def passages(topic, sources, budget_words=1500):
    """The most topic-relevant sentences of each source (kept in source order), fenced per source for the extractor."""
    tw = content_words(topic)
    per = max(250, budget_words // max(1, len(sources)))
    blocks = []
    for s in sources:
        sents = [x.strip() for x in re.split(r"(?<=[.!?])\s+", s["text"]) if 6 <= len(x.split()) <= 70]
        scored = sorted(range(len(sents)), key=lambda i: (-len(tw & content_words(sents[i])) - (0.6 if re.search(r"\d", sents[i]) else 0), i))
        keep, n = set(), 0
        for i in scored:
            if n >= per:
                break
            keep.add(i)
            n += len(sents[i].split())
        body = " ".join(sents[i] for i in sorted(keep))
        blocks.append(f"[{s['id']}] {s['title'][:80]}\n{body}")
    return "\n\n".join(blocks)


# ---------------------------------------------------------------------------------------------- the fact sheet
FACT_SCHEMA = {"type": "object", "properties": {"facts": {"type": "array", "minItems": 1, "maxItems": 18, "items": {"type": "object", "properties": {
    "claim": {"type": "string"}, "source": {"type": "string"}, "quote": {"type": "string"},
    "kind": {"type": "string", "enum": ["number", "date", "name", "mechanism", "definition", "event", "other"]}},
    "required": ["claim", "source", "quote"]}}}, "required": ["facts"]}
VERDICT_SCHEMA = {"type": "object", "properties": {"label": {"type": "string", "enum": ["supported", "unsupported", "contradicted"]},
                                                   "reason": {"type": "string"}}, "required": ["label", "reason"]}
CLAIM_SCHEMA = {"type": "object", "properties": {"claim": {"type": "string"}}, "required": ["claim"]}


class FactSheet:
    def __init__(self, topic, sources, facts, rejected=None, dropped=0):
        self.topic = topic
        self.sources = sources
        self.facts = facts          # [{id, claim, quote, source, url, kind}]
        self.rejected = rejected or []
        self.dropped = dropped
        self.premise_result = None
        self.byid = {f["id"]: f for f in facts}

    @classmethod
    def build(cls, roles, topic, sources, log=print, max_facts=14, min_facts=3):
        if not sources:
            raise Refused(f"no usable sources found for '{topic}': a factual short needs sources, so it was not made")
        src_by = {s["id"]: s for s in sources}
        norms = {s["id"]: norm(s["text"]) for s in sources}
        gram = {k: grams(v.split()) for k, v in norms.items()}
        user = P("extract", topic=topic, sources=passages(topic, sources), n=max_facts, ids=", ".join(src_by))
        r = roles.ask("extract", P("system"), user, FACT_SCHEMA, max_tokens=2600, temperature=0.2, retries=1)
        facts, rejected = [], []
        for f in (r.get("facts") or [])[: max_facts + 4]:
            if not isinstance(f, dict):
                continue
            claim = re.sub(r"\s+", " ", str(f.get("claim") or "")).strip()[:300]
            quote = re.sub(r"\s+", " ", str(f.get("quote") or "")).strip()[:500]
            sid = str(f.get("source") or "").strip().strip("[]")
            why = None
            if not claim or len(claim.split()) < 3:
                why = "empty claim"
            elif sid not in src_by:
                why = f"unknown source {sid!r}"
            elif INJECTION.search(claim) or INJECTION.search(quote):
                why = "instruction-like text"
            elif not quote_in(quote, norms[sid], gram[sid]):
                hit = next((k for k in norms if quote_in(quote, norms[k], gram[k])), None)  # right quote, wrong source id
                if hit:
                    sid = hit
                else:
                    why = "quote not found in the source"
            if not why:
                cn = digit_numbers(claim) - TRIVIAL_NUMS
                qn = numbers(quote)
                miss = [x for x in cn if x not in qn]
                if miss:
                    why = f"claim number(s) {', '.join(f'{x:g}' for x in miss)} not in its quote"
            if not why and any(difflib.SequenceMatcher(None, norm(claim), norm(x["claim"])).ratio() > 0.85 for x in facts):
                why = "duplicate"
            if why:
                rejected.append({"claim": claim[:160], "why": why})
                continue
            facts.append({"id": f"F{len(facts) + 1}", "claim": claim, "quote": quote, "source": sid, "url": src_by[sid]["url"],
                          "title": src_by[sid]["title"], "kind": f.get("kind") or "other"})
            if len(facts) >= max_facts:
                break
        log(f"facts: {len(facts)} fact(s) kept, {len(rejected)} rejected" + (f" ({'; '.join(sorted({x['why'] for x in rejected}))[:160]})" if rejected else ""))
        if len(facts) < min_facts:
            raise Refused(f"only {len(facts)} verifiable fact(s) found for '{topic}' (need {min_facts}); not making a factual short from that")
        return cls(topic, sources, facts, rejected, sum(s.get("dropped", 0) for s in sources))

    # -- prompt views
    def listing(self, with_quotes=True):
        return "\n".join(f"{f['id']}: {f['claim']}" + (f'  [quote: "{f["quote"][:220]}"]' if with_quotes else "") for f in self.facts)

    def quotes_for(self, ids):
        return [self.byid[i] for i in ids if i in self.byid]

    # -- premise
    def premise(self, roles, topic, log=print):
        """The topic's central claim (what a viewer will believe from the title) must be supported by the fact sheet."""
        c = roles.ask("check", P("system"), P("claim", topic=topic), CLAIM_SCHEMA, max_tokens=120, temperature=0.0, retries=1)
        claim = re.sub(r"\s+", " ", str(c.get("claim") or topic)).strip()[:300]
        v = verify(roles, claim, self.facts, tag="premise")
        self.premise_result = {"topic": topic, "central_claim": claim, **v}
        log(f"facts: premise '{claim}': {v['label']} ({v['reason'][:120]})")
        if v["label"] == "contradicted":
            raise Refused(f"the topic's premise is false according to the sources: \"{claim}\" — {v['reason']}", self.premise_result)
        if v["label"] != "supported":
            raise Refused(f"the sources do not support the topic's premise \"{claim}\" ({v['reason']}); not making it", self.premise_result)
        return self.premise_result

    # -- output
    def write(self, pd, result=None, extra=None):
        dd = Path(pd) / "director"
        dd.mkdir(parents=True, exist_ok=True)
        used = sorted({i for l in (result or {}).get("lines", []) for i in l.get("facts", [])}, key=lambda x: int(x[1:]))
        srcs = []
        for s in self.sources:
            if any(self.byid[i]["source"] == s["id"] for i in used) or not used:
                srcs.append({"id": s["id"], "url": s["url"], "title": s["title"]})
        doc = {"topic": self.topic, "premise": self.premise_result, "facts": self.facts, "used": used, "rejected": self.rejected,
               "sources": [{"id": s["id"], "url": s["url"], "title": s["title"], "kind": s.get("kind")} for s in self.sources],
               "cited_sources": srcs, "injection_sentences_dropped": self.dropped, **(result or {}), **(extra or {})}
        (dd / "facts.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False))
        (dd / "sources.json").write_text(json.dumps({"title": self.topic, "urls": [s["url"] for s in (srcs or doc["sources"])],
                                                     "sources": srcs or doc["sources"]}, indent=1, ensure_ascii=False))
        return doc


# ---------------------------------------------------------------------------------------------- line checks
BELIEF = re.compile(r"\b(?:think|thinks|thought|heard|hear|say|says|said|believe|believes|myth|supposedly|apparently|everyone knows|"
                    r"right\?|isn't it|doesn't it|aren't they|guess|bet|probably|maybe|must be|i assume)\b|\?", re.I)
CAP_NAME = re.compile(r"(?<![.!?]\s)(?<!^)\b([A-Z][a-z]{2,}(?:\s+[A-Z][a-z]{2,})*)")


def line_problems(say, cited, allow_names=(), extra_numbers=()):
    """Deterministic: every number / year / unit and proper name in `say` must be in the facts the line cites."""
    probs = []
    txt = " ".join(f["claim"] + " " + f["quote"] for f in cited)
    have = numbers(txt) | {float(x) for x in extra_numbers}
    for x in sorted(digit_numbers(say) - TRIVIAL_NUMS):
        if x not in have:
            probs.append(f"says {x:g}, which is not in the cited facts (copy numbers from the fact sheet)")
    low = norm(txt)
    allow = {a.lower() for a in allow_names}
    for m in CAP_NAME.finditer(say):
        nm = m.group(1)
        if nm.lower() in allow or nm.lower() in STOP or nm.lower() in {"i'm", "it's", "that's"}:
            continue
        if not all(w.lower() in low for w in nm.split()):
            probs.append(f"names '{nm}', which is not in the cited facts")
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(%|percent|degrees?|°|kilometres?|kilometers?|km|miles?|metres?|meters?|feet|foot|kg|kilograms?|pounds?|tons?|tonnes?|"
                         r"seconds?|minutes?|hours?|days?|years?|times)", norm(say)):
        num, unit = m.group(1), m.group(2).rstrip("s")
        if float(num) in TRIVIAL_NUMS:
            continue
        if not re.search(re.escape(num) + r"\s*(?:" + re.escape(unit) + r"|" + {"%": "percent", "percent": "%", "degree": "°", "°": "degree"}.get(unit, unit) + ")", low):
            probs.append(f"'{m.group(0)}': that number with that unit is not in the cited facts")
    return probs


def verify(roles, statement, cited, tag="line"):
    """Separate verifier pass: sees ONLY the statement and its cited quotes (never the topic or the script)."""
    if not cited:
        return {"label": "unsupported", "reason": "no fact cited"}
    ev = "\n".join(f"Q{k + 1}: \"{f['quote'][:400]}\"" for k, f in enumerate(cited[:8]))
    r = roles.ask("verify", P("verify_system"), P("verify", statement=statement, evidence=ev), VERDICT_SCHEMA, max_tokens=160,
                  temperature=0.0, retries=1, tag=f"verify-{tag}")
    lab = r.get("label") if r.get("label") in ("supported", "unsupported", "contradicted") else "unsupported"
    return {"label": lab, "reason": re.sub(r"\s+", " ", str(r.get("reason") or ""))[:240]}


# ---------------------------------------------------------------------------------------------- the gate
class Gate:
    """lines: [{say, facts: [ids], stance: assert|myth|guess|question|reaction|analogy, ...}] (any extra keys are kept).
    rewrite(items) -> {index: {"say", "facts"}} for items [{i, say, facts, problems}]; can_cut(i, lines) -> bool."""

    VERIFY_STANCES = ("assert",)

    def __init__(self, roles, sheet, log=print, allow_names=(), extra_numbers=()):
        self.roles, self.sheet, self.log = roles, sheet, log
        self.allow_names = allow_names
        self.extra_numbers = extra_numbers

    def factual(self, l):
        st = l.get("stance") or "assert"
        say = l.get("say") or ""
        if st in ("question", "reaction") and (re.search(r"\d", say) or (len(say.split()) > 9 and "?" not in say)):
            return True  # a "reaction" carrying a claim is checked like one
        return st in self.VERIFY_STANCES

    def check_one(self, l, cache):
        say = l.get("say") or ""
        ids = [i for i in (l.get("facts") or []) if i in self.sheet.byid]
        st = l.get("stance") or "assert"
        if st in ("myth", "guess"):
            if not BELIEF.search(say):
                return {"label": "unsupported", "reason": "a myth or guess must be framed as a belief or a question (\"everyone says…\", \"I heard…\", \"…, right?\")", "problems": []}
            return {"label": "n/a", "reason": st, "problems": []}
        if not self.factual(l):
            probs = line_problems(say, self.sheet.quotes_for(ids), self.allow_names, self.extra_numbers) if re.search(r"\d", say) else []
            return {"label": "n/a" if not probs else "unsupported", "reason": st if not probs else "; ".join(probs), "problems": probs}
        cited = self.sheet.quotes_for(ids)
        probs = line_problems(say, cited, self.allow_names, self.extra_numbers)
        if not ids:
            return {"label": "unsupported", "reason": "a factual line must cite the fact ids it uses", "problems": ["cite fact ids"]}
        if probs:
            return {"label": "unsupported", "reason": "; ".join(probs), "problems": probs}
        key = (say, tuple(ids))
        if key not in cache:
            cache[key] = verify(self.roles, say, cited)
        return dict(cache[key], problems=[])

    def run(self, lines, rewrite, can_cut=lambda i, lines, gone: False, rounds=2):
        lines = [dict(l) for l in lines]
        cache, verdicts = {}, [None] * len(lines)
        cut = []
        for rnd in range(rounds + 1):
            for i, l in enumerate(lines):
                if verdicts[i] is None:
                    verdicts[i] = self.check_one(l, cache)
            bad = [i for i, v in enumerate(verdicts) if v["label"] in ("unsupported", "contradicted")]
            self.log(f"facts: verify round {rnd}: {len(lines) - len(bad)}/{len(lines)} lines pass" + (
                f"; rewriting {', '.join(str(i + 1) for i in bad)}" if bad and rnd < rounds else ""))
            if not bad:
                break
            if rnd == rounds:  # out of repair rounds: cut what the structure can lose; the rest means refusal
                gone = set()
                for i in bad:
                    if can_cut(i, lines, gone):
                        gone.add(i)
                        verdicts[i] = {"label": "cut", "reason": verdicts[i]["reason"], "problems": []}
                break
            items = [{"i": i, "say": lines[i]["say"], "facts": lines[i].get("facts") or [], "stance": lines[i].get("stance"),
                      "problems": verdicts[i]["reason"], "label": verdicts[i]["label"]} for i in bad]
            fixes = rewrite(items) or {}
            for i in bad:
                fx = fixes.get(i)
                if fx and str(fx.get("say") or "").strip():
                    lines[i] = dict(lines[i], say=fx["say"], facts=[x for x in fx.get("facts") or [] if x in self.sheet.byid],
                                    **({"stance": fx["stance"]} if fx.get("stance") else {}))
                    verdicts[i] = None
        keep, out = [], []
        for i, (l, v) in enumerate(zip(lines, verdicts)):
            if v["label"] == "cut":
                cut.append({"n": i + 1, "say": l["say"], "reason": v["reason"]})
                continue
            out.append(dict(l, verdict=v["label"], verdict_reason=v["reason"]))
            keep.append(i)
        left = [l for l in out if l["verdict"] in ("unsupported", "contradicted")]
        res = {"lines": [{"n": k + 1, "say": l["say"], "facts": l.get("facts") or [], "stance": l.get("stance"), "verdict": l["verdict"],
                          "reason": l["verdict_reason"]} for k, l in enumerate(out)], "cut": cut,
               "verified": sum(1 for l in out if l["verdict"] == "supported"), "unchecked": sum(1 for l in out if l["verdict"] == "n/a")}
        if left:
            res["refused"] = True
            raise Refused("after two repair rounds the script still has unsupported lines: " +
                          "; ".join(f"\"{l['say'][:70]}\" ({l['verdict']}: {l['verdict_reason'][:90]})" for l in left[:3]), res)
        return out, res
