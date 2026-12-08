"""Local stats store (~/VideoStudio/publish/stats.db), CSV / key=value import, report math, YouTube Analytics adapter."""
import shlex
import csv
import io
import json
import os
import re
import sqlite3
import time
import urllib.parse
from datetime import date, timedelta

from .limits import ALIASES, PLATFORMS

METRICS = ["views", "engaged_views", "avg_view_duration", "avg_view_pct", "likes", "comments", "shares", "saves",
           "follows", "impressions", "reach", "duration"]
# header / key aliases (lowercased, non-alnum stripped) -> metric
ALIAS = {
    "views": "views", "videoviews": "views", "plays": "views", "totalplays": "views",
    "engagedviews": "engaged_views",
    "avgviewduration": "avg_view_duration", "averageviewduration": "avg_view_duration", "avgwatchtime": "avg_view_duration",
    "averagewatchtime": "avg_view_duration", "averagewatchtimeseconds": "avg_view_duration",
    "avgviewpct": "avg_view_pct", "averagepercentageviewed": "avg_view_pct", "averageviewpercentage": "avg_view_pct",
    "averagepercentageviewed%": "avg_view_pct", "watchedfullvideo": None, "avgpercentage": "avg_view_pct",
    "likes": "likes", "comments": "comments", "commentsadded": "comments",
    "shares": "shares", "sends": "shares", "sharesorsends": "shares",
    "saves": "saves", "favorites": "saves", "bookmarks": "saves",
    "follows": "follows", "followers": "follows", "newfollowers": "follows", "subscribersgained": "follows", "subscribers": "follows",
    "impressions": "impressions", "reach": "reach", "accountsreached": "reach",
    "duration": "duration", "length": "duration", "videolength": "duration",
}
KEYS = {"project": "project", "platform": "platform", "videoid": "video_id", "video": "video_id", "id": "video_id",
        "content": "video_id", "videoidentifier": "video_id"}
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-]{0,120}$")
VID_RE = re.compile(r"^[A-Za-z0-9_\-:.]{1,128}$")


class StatsError(RuntimeError):
    pass


def db_path(home):
    return home / "publish" / "stats.db"


def connect(home):
    p = db_path(home)
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(p.parent, 0o700)
    except OSError:
        pass
    con = sqlite3.connect(str(p))
    cols = ", ".join(f"{m} REAL" for m in METRICS)
    con.execute(f"CREATE TABLE IF NOT EXISTS stats (project TEXT NOT NULL, platform TEXT NOT NULL, video_id TEXT NOT NULL, "
                f"{cols}, source TEXT, updated REAL, PRIMARY KEY (project, platform, video_id))")
    con.commit()
    return con


def _key(s):
    return re.sub(r"[^a-z0-9%]", "", str(s).lower()).replace("%", "")


def _num(v):
    s = str(v or "").strip().replace(",", "")
    if not s or s in ("-", "—"):
        return None
    m = re.fullmatch(r"(\d+):(\d{1,2}):(\d{1,2})", s) or re.fullmatch(r"()(\d+):(\d{1,2})", s)
    if m:
        h = int(m.group(1) or 0)
        return float(h * 3600 + int(m.group(2)) * 60 + int(m.group(3)))
    s = s.rstrip("%s")
    mult = 1
    if s[-1:].lower() in ("k", "m"):
        mult = 1000 if s[-1].lower() == "k" else 1_000_000
        s = s[:-1]
    try:
        x = float(s) * mult
    except ValueError:
        return None
    return x if x == x and 0 <= x < 1e13 else None


def normalize(rec, defaults=None):
    """dict of raw key -> value -> validated row dict, or raises StatsError."""
    row = dict(defaults or {})
    for k, v in rec.items():
        kk = _key(k)
        if kk in KEYS:
            row[KEYS[kk]] = str(v).strip()
        elif kk in ALIAS and ALIAS[kk]:
            n = _num(v)
            if n is not None:
                row[ALIAS[kk]] = n
    proj = row.get("project", "")
    plat = ALIASES.get(str(row.get("platform", "")).strip().lower())
    vid = row.get("video_id") or ""
    if not NAME_RE.match(proj or ""):
        raise StatsError(f"bad or missing project name: {proj!r}")
    if not plat:
        raise StatsError(f"unknown platform: {row.get('platform')!r} (use {', '.join(PLATFORMS)})")
    if not VID_RE.match(vid):
        raise StatsError(f"bad or missing video id for {proj}")
    row["platform"] = plat
    if row.get("avg_view_pct") is not None and row["avg_view_pct"] > 100:
        raise StatsError(f"average view percentage over 100 for {proj}")
    return row


def parse_text(text, defaults=None):
    """CSV with a header row, or key=value lines (records separated by blank lines or one record per line)."""
    text = text.lstrip("﻿")
    first = next((ln for ln in text.splitlines() if ln.strip()), "")
    rows = []
    if "=" not in first and ("," in first or "\t" in first):
        dialect = "excel-tab" if "\t" in first and "," not in first else "excel"
        for rec in csv.DictReader(io.StringIO(text), dialect=dialect):
            if not any((v or "").strip() for v in rec.values()):
                continue
            if any(str(v).strip().lower() == "total" for v in rec.values()):
                continue      # YouTube Studio exports start with a Total row
            rows.append(normalize(rec, defaults))
        return rows
    blocks, cur = [], {}
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            if cur:
                blocks.append(cur)
                cur = {}
            continue
        pairs = re.findall(r"([A-Za-z_][A-Za-z0-9_ %()]*?)\s*[=:]\s*(\"[^\"]*\"|[^\s,;]+)", ln)
        if len(pairs) > 1 and cur:   # one full record per line
            blocks.append(cur)
            cur = {}
        for k, v in pairs:
            cur[k.strip()] = v.strip('"')
        if len(pairs) > 1:
            blocks.append(cur)
            cur = {}
    if cur:
        blocks.append(cur)
    return [normalize(b, defaults) for b in blocks]


def upsert(con, rows, source):
    n = 0
    for r in rows:
        cols = ["project", "platform", "video_id"] + [m for m in METRICS if r.get(m) is not None] + ["source", "updated"]
        vals = [r["project"], r["platform"], r["video_id"]] + [r[m] for m in METRICS if r.get(m) is not None] + [source, time.time()]
        upd = ", ".join(f"{c}=excluded.{c}" for c in cols[3:])
        con.execute(f"INSERT INTO stats ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))}) "
                    f"ON CONFLICT(project, platform, video_id) DO UPDATE SET {upd}", vals)
        n += 1
    con.commit()
    return n


def all_rows(con):
    cur = con.execute("SELECT * FROM stats")
    names = [d[0] for d in cur.description]
    return [dict(zip(names, r)) for r in cur.fetchall()]


# ----------------------------------------------------------------------------- report math
def per_video(r):
    """Derived rates for one row (None where the inputs are missing)."""
    views = r.get("views") or 0
    base = r.get("reach") or r.get("impressions") or views or 0
    hold = None
    if r.get("avg_view_pct") is not None:
        hold = r["avg_view_pct"] / 100
    elif r.get("avg_view_duration") is not None and r.get("duration"):
        hold = min(2.0, r["avg_view_duration"] / r["duration"])
    return {"hold": hold,
            "shares_per_reach": (r["shares"] / base) if base and r.get("shares") is not None else None,
            "saves_per_reach": (r["saves"] / base) if base and r.get("saves") is not None else None,
            "follows_per_1k": (1000 * r["follows"] / views) if views and r.get("follows") is not None else None}


def group_stats(rows, dims, attrs):
    """rows + attrs[project] -> {dim: {value: {n, hold, shares_per_reach, saves_per_reach, follows_per_1k}}}.
    Rates are pooled (sum numerator / sum denominator); hold is the mean of per-video hold."""
    out = {}
    for dim in dims:
        groups = {}
        for r in rows:
            a = attrs.get(r["project"], {})
            v = r["platform"] if dim == "platform" else (a.get(dim) or "unknown")
            groups.setdefault(v, []).append(r)
        res = {}
        for v, rs in groups.items():
            holds = [h for h in (per_video(r)["hold"] for r in rs) if h is not None]

            def pooled(num, den_fn, scale=1.0):
                pairs = [(r.get(num), den_fn(r)) for r in rs if r.get(num) is not None and den_fn(r)]
                if not pairs:
                    return None
                return scale * sum(a for a, _ in pairs) / sum(b for _, b in pairs)
            reach = lambda r: r.get("reach") or r.get("impressions") or r.get("views")  # noqa: E731
            res[v] = {"n": len(rs), "hold": (sum(holds) / len(holds)) if holds else None, "n_hold": len(holds),
                      "shares_per_reach": pooled("shares", reach), "saves_per_reach": pooled("saves", reach),
                      "follows_per_1k": pooled("follows", lambda r: r.get("views"), 1000.0),
                      "low_n": len(rs) < 10}
        out[dim] = res
    return out


def lessons(groups, min_gap=0.05):
    """Plain-text suggestions comparing best vs worst group per dimension (hold rate). Never written automatically."""
    out = []
    for dim, res in groups.items():
        if dim == "platform":
            continue
        g = [(v, s) for v, s in res.items() if s["hold"] is not None and v != "unknown"]
        if len(g) < 2:
            continue
        g.sort(key=lambda x: -x[1]["hold"])
        (bv, bs), (wv, ws) = g[0], g[-1]
        if bs["hold"] - ws["hold"] < min_gap:
            continue
        tentative = bs["n"] < 10 or ws["n"] < 10
        # values come from imported stats / project metadata: keep only plain words before they reach lesson text
        bv, wv = (re.sub(r"[^A-Za-z0-9 _.-]", "", str(v))[:40] or "?" for v in (bv, wv))
        txt = (f"{dim.replace('_', ' ')} '{bv}' held viewers better than '{wv}' ({bs['hold'] * 100:.0f}% vs "
               f"{ws['hold'] * 100:.0f}% average view, n={bs['n']} vs {ws['n']}); prefer '{bv}'")
        if tentative:
            txt += " (tentative: fewer than 10 videos)"
        out.append({"dimension": dim, "better": bv, "worse": wv, "text": txt, "tentative": tentative,
                    "command": f"studio learn add {shlex.quote(txt)} --niche short"})
    return out


def fmt(x, pct=False, digits=2):
    if x is None:
        return "-"
    return f"{x * 100:.1f}%" if pct else f"{x:.{digits}f}"


def report_md(groups, lessons_, total):
    L = ["# Release stats report", "", f"Videos with stats: {total}. Rates are pooled per group; hold = mean average-view "
         "percentage. Groups with n < 10 are marked **low n** - treat them as noise, not a finding.", ""]
    for dim, res in groups.items():
        L += [f"## By {dim.replace('_', ' ')}", "", "| group | n | hold | shares/sends per reach | saves per reach | follows per 1k views |",
              "|---|---|---|---|---|---|"]
        for v, s in sorted(res.items(), key=lambda kv: -kv[1]["n"]):
            L.append(f"| {v}{' (**low n**)' if s['low_n'] else ''} | {s['n']} | {fmt(s['hold'], True)} | "
                     f"{fmt(s['shares_per_reach'], True)} | {fmt(s['saves_per_reach'], True)} | {fmt(s['follows_per_1k'])} |")
        if any(s["low_n"] for s in res.values()):
            L.append("")
            L.append("Warning: some groups have fewer than 10 videos; differences there are probably chance.")
        L.append("")
    L += ["## Suggested lessons (not saved)", ""]
    if lessons_:
        L += ["Accept one by running the command yourself:", ""]
        for x in lessons_:
            L.append(f"- {x['text']}  \n  `{x['command']}`")
    else:
        L.append("None yet - not enough contrast between groups.")
    return "\n".join(L) + "\n"


# ----------------------------------------------------------------------------- YouTube Analytics adapter
YT_ANALYTICS_URL = "https://youtubeanalytics.googleapis.com/v2/reports"
YT_METRICS = ["views", "engagedViews", "averageViewDuration", "averageViewPercentage", "likes", "comments", "shares",
              "subscribersGained"]
YT_MAP = {"views": "views", "engagedViews": "engaged_views", "averageViewDuration": "avg_view_duration",
          "averageViewPercentage": "avg_view_pct", "likes": "likes", "comments": "comments", "shares": "shares",
          "subscribersGained": "follows"}


def youtube_pull(video_ids, token_fn, request_fn, days=28, today=None):
    """Documented endpoint: GET youtubeanalytics.googleapis.com/v2/reports (ids=channel==MINE, dimensions=video,
    filters=video==id1,id2,...). Needs the yt-analytics.readonly scope. token_fn() -> access token (never printed);
    request_fn(method, url, headers) -> (status, headers, bytes). Returns {video_id: {metric: value}}."""
    ids = [v for v in video_ids if VID_RE.match(v)]
    if not ids:
        return {}
    today = today or date.today()
    out = {}
    for i in range(0, len(ids), 200):
        chunk = ids[i:i + 200]
        q = {"ids": "channel==MINE", "startDate": (today - timedelta(days=max(1, days))).isoformat(),
             "endDate": today.isoformat(), "metrics": ",".join(YT_METRICS), "dimensions": "video",
             "filters": "video==" + ",".join(chunk), "maxResults": str(len(chunk))}
        url = YT_ANALYTICS_URL + "?" + urllib.parse.urlencode(q)
        st, _, data = request_fn("GET", url, {"Authorization": "Bearer " + token_fn(), "Accept": "application/json"})
        if st == 403:
            raise StatsError("YouTube Analytics refused (HTTP 403): the saved sign-in lacks the yt-analytics.readonly "
                             "scope - reconnect with analytics access")
        if st != 200:
            raise StatsError(f"YouTube Analytics HTTP {st}")
        d = json.loads(data or b"{}")
        heads = [h.get("name") for h in d.get("columnHeaders") or []]
        for row in d.get("rows") or []:
            rec = dict(zip(heads, row))
            vid = str(rec.get("video") or "")
            if vid:
                out[vid] = {YT_MAP[k]: float(v) for k, v in rec.items() if k in YT_MAP and v is not None}
    return out
