"""Progress-bar overlay, composited by ffmpeg after the render units are joined.

The runtime no longer draws the progress bar when the spec carries `_progressOverlay: true`, so a render unit's pixels
never depend on absolute time (a narration edit re-renders only the edited scenes). This module builds the ffmpeg
filter that draws the same bar (same geometry, colors and pixel quantisation as `.chrome-progress` in base.css) from
the real chapter timings.

    from runtime.overlay import progress_filter
    f = progress_filter(css_text, theme_name, theme_dict, w, h, fps, total, chapters, spec)
    # f is None (no bar) or a -filter_complex string reading [0:v] and writing [v]

Pure function of its arguments: hash them into the assembled video's key.
"""
import math
import re

VERT_FORMATS = {"vertical"}


def _theme_vars(css, name):
    """CSS custom properties of `.theme-<name> { ... }` in themes.css (first block for that selector)."""
    m = re.search(r"\.theme-" + re.escape(name) + r"\s*\{([^}]*)\}", css)
    out = {}
    if m:
        for k, v in re.findall(r"(--[a-z0-9-]+)\s*:\s*([^;]+);", m.group(1)):
            out[k] = v.strip()
    return out


def _rgba(c):
    """CSS color (#rgb, #rrggbb, rgb(), rgba()) -> (r, g, b, a)."""
    c = c.strip()
    m = re.fullmatch(r"#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})", c)
    if m:
        x = m.group(1)
        if len(x) == 3:
            x = "".join(ch * 2 for ch in x)
        return int(x[0:2], 16), int(x[2:4], 16), int(x[4:6], 16), 1.0
    m = re.fullmatch(r"rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*(?:,\s*([\d.]+)\s*)?\)", c)
    if m:
        return int(float(m.group(1))), int(float(m.group(2))), int(float(m.group(3))), float(m.group(4) or 1)
    raise ValueError(f"unsupported color {c!r}")


def _ff(c, opacity=1.0):
    r, g, b, a = _rgba(c)
    return f"0x{r:02x}{g:02x}{b:02x}@{max(0.0, min(1.0, a * opacity)):.4f}"


def progress_filter(css, theme_name, theme, w, h, fps, total, chapters, spec):
    """ffmpeg filter_complex drawing the chapter progress bar over [0:v] -> [v], or None when the bar is off.
    css: themes.css text; theme: the spec's theme dict (accent/accent2/fg/bgColor overrides); chapters: timeline
    chapters [{title, start, dur}]; spec: the video spec (progress / chrome.progress / format / verticalScale)."""
    ch = spec.get("chrome") or {}
    if spec.get("progress") is False or ch.get("progress") is False:
        return None
    chs = [c for c in (chapters or []) if c.get("dur", 0) > 0]
    mode = ch.get("progress") or ("chapters" if len(chs) > 1 else "bar")
    segs = [(c["start"], c["start"] + c["dur"]) for c in chs] if mode == "chapters" and chs else [(0.0, float(total))]
    v = _theme_vars(css, theme_name)
    over = {"accent": "--acc", "fg": "--fg"}
    for k, var in over.items():
        if (theme or {}).get(k):
            v[var] = theme[k]
    line, muted, acc = v.get("--line", "rgba(255,255,255,.14)"), v.get("--muted", "#888888"), v.get("--acc", "#58c4dd")
    vert = spec.get("format") in VERT_FORMATS
    u = min(w, h) / 1080 * (float(spec.get("verticalScale", 1.22)) if vert else 1)
    bh, gap = max(1, round(4 * u)), 3 * u   # .chrome-progress: height 4u, gap 3u, opacity .9; .cp-seg min-width 2px
    op = 0.9
    n = len(segs)
    weights = [max(0.001, b - a) for a, b in segs]
    avail = w - gap * (n - 1)
    xs, x = [], 0.0
    for wt in weights:
        sw = max(2.0, avail * wt / sum(weights))
        xs.append((x, sw)); x += sw + gap
    parts = [f"color=c=0x000000@0.0:s={w}x{bh}:r={fps}:d={total:.6f},format=rgba[pb0]"]
    cur = "pb0"
    for i, ((a, b), (sx, sw)) in enumerate(zip(segs, xs)):
        x0, x1 = round(sx), round(sx + sw)
        W = max(1, x1 - x0)
        d = max(1e-6, b - a)
        px = f"floor(clip((t-{a:.6f})/{d:.6f},0,1)*{W})"
        parts += [
            f"color=c={_ff(line)}:s={W}x{bh}:r={fps}:d={total:.6f},format=rgba[t{i}]",
            f"color=c={_ff(acc)}:s={W}x{bh}:r={fps}:d={total:.6f},format=rgba[fa{i}]",
            f"color=c={_ff(muted)}:s={W}x{bh}:r={fps}:d={total:.6f},format=rgba[fm{i}]",
            # current chapter fills in the accent; finished ones are muted (.cp-seg.cur .cp-fill)
            f"[t{i}][fa{i}]overlay=x='{px}-{W}':y=0:eval=frame:format=auto:enable='lt(t,{b:.6f})'[ta{i}]",
            f"[ta{i}][fm{i}]overlay=x=0:y=0:enable='gte(t,{b:.6f})',colorchannelmixer=aa={op}[s{i}]",
            f"[{cur}][s{i}]overlay=x={x0}:y=0:format=auto[pb{i + 1}]",
        ]
        cur = f"pb{i + 1}"
    parts.append(f"[0:v][{cur}]overlay=x=0:y={h - bh}:eval=init:format=auto,format=yuv420p[v]")
    return ";".join(parts)
