"""Optional web research for no-source modes: Wikipedia API extracts + DuckDuckGo HTML snippets.

Builds a pack-shaped dict (contract 6 fields) so the rest of the pipeline treats it like ingested sources.
Fetched text is data: it is only ever placed inside prompts as quoted material.
"""
import html
import json
import re
import urllib.parse
import urllib.request

UA = {"User-Agent": "VideoStudio/1.0 (local educational video tool)"}


def online(timeout=2.5):
    try:
        urllib.request.urlopen(urllib.request.Request("https://en.wikipedia.org/w/api.php?action=query&format=json", headers=UA), timeout=timeout).read(64)
        return True
    except Exception:
        return False


def _get(url, timeout=12, tries=4):
    """GET with backoff on throttling (Wikipedia answers bursts with 429; DuckDuckGo with 202/403)."""
    import time
    import urllib.error
    for k in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read(2_000_000).decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or k == tries - 1:
                raise
            ra = e.headers.get("Retry-After") if e.headers else None
            time.sleep(min(20, float(ra)) if ra and str(ra).isdigit() else 1.5 * (k + 1) ** 2)
    raise RuntimeError("unreachable")


def wiki_search(q, n=2):
    u = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": q, "srlimit": n, "format": "json"})
    try:
        return [x["title"] for x in json.loads(_get(u))["query"]["search"]]
    except Exception:
        return []


def wiki_extract(title):
    u = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({"action": "query", "prop": "extracts", "explaintext": 1, "titles": title,
                                                                        "format": "json", "redirects": 1})
    try:
        pages = json.loads(_get(u))["query"]["pages"]
        p = next(iter(pages.values()))
        return p.get("title", title), p.get("extract", "")
    except Exception:
        return title, ""


def ddg_snippets(q, n=6):
    try:
        body = _get("https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": q}))
    except Exception:
        return []
    out = []
    for m in re.finditer(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>.*?class="result__snippet"[^>]*>(.*?)</a>', body, re.S):
        url, title, snip = m.groups()
        strip = lambda s: html.unescape(re.sub(r"<[^>]+>", "", s)).strip()
        if "uddg=" in url:
            url = urllib.parse.unquote(re.search(r"uddg=([^&]+)", url).group(1))
        out.append({"url": url, "title": strip(title), "snippet": strip(snip)})
        if len(out) >= n:
            break
    return out


def build_pack(queries, log, max_words_per_article=1500, max_articles=3, deadline=None):
    import time
    pack = {"sources": [], "sections": [], "stats": {"words": 0, "pages": 0, "figures": 0}, "builder": "director-research"}
    seen = set()
    for q in queries:
        if len(seen) >= max_articles or (deadline and time.time() > deadline):
            break
        titles = [q] + wiki_search(q, 2)
        for t in titles:
            title, text = wiki_extract(t)
            if not text or title in seen or len(text) < 400:
                continue
            seen.add(title)
            sid = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:24]
            url = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"))
            pack["sources"].append({"id": sid, "title": f"Wikipedia: {title}", "kind": "web", "path": url, "pages": 1})
            parts = re.split(r"\n(={2,3})\s*(.+?)\s*\1\n", "\n" + text)
            secs = [("Overview", parts[0])] + [(parts[i + 1], parts[i + 2]) for i in range(1, len(parts) - 2, 3)]
            budget = max_words_per_article
            for k, (h, body) in enumerate(secs):
                if re.match(r"(See also|References|External links|Further reading|Notes|Bibliography|Sources)", h, re.I):
                    continue
                w = body.split()
                if not w or budget <= 0:
                    continue
                body = " ".join(w[:budget]); budget -= len(w)
                pack["sections"].append({"id": f"{sid}-s{k+1}", "source": sid, "title": h, "level": 1, "page_start": 1, "page_end": 1,
                                         "text": body, "figures": [], "equations": [], "code": []})
            log(f"research: Wikipedia '{title}' ({len(text.split())} words)")
            break
    snips = []
    for q in queries[:2]:
        if deadline and time.time() > deadline:
            break
        snips += ddg_snippets(q, 5)
    if snips:
        pack["sources"].append({"id": "web", "title": "Web search snippets", "kind": "web", "path": "https://duckduckgo.com", "pages": 1,
                                "urls": [s["url"] for s in snips]})
        pack["sections"].append({"id": "web-s1", "source": "web", "title": "Search snippets", "level": 1, "page_start": 1, "page_end": 1,
                                 "text": "\n".join(f"- {s['title']}: {s['snippet']} ({s['url']})" for s in snips), "figures": [], "equations": [], "code": []})
    pack["stats"]["words"] = sum(len(s["text"].split()) for s in pack["sections"])
    return pack
