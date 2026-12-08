"""Platform limits and UI-overlay bands used by `studio release`.

Every number carries its source. `verified` = read on the platform's own help/developer page on 2026-12-07.
`UNVERIFIED` = the official page could not be read or does not state it; the value is a conservative choice and
should be re-checked by hand. Durations in seconds, sizes in bytes, text in characters.
"""

GB = 1024 ** 3
MB = 1024 ** 2

PLATFORMS = {
    # YouTube Shorts (vertical/square, <= 3 min) / long-form for 16:9 masters.
    #   3-min Shorts: https://support.google.com/youtube/answer/15424877  (verified)
    #   256 GB / 12 h upload cap: https://support.google.com/youtube/answer/71673  (verified page title; size per page)
    #   title 100 / description 5000: https://developers.google.com/youtube/v3/docs/videos#snippet  (verified, as in publish.py)
    "yt": {"name": "youtube", "label": "YouTube Shorts", "short_max_s": 180, "max_s": 12 * 3600, "max_bytes": 256 * GB,
           "title": 100, "caption": 5000, "tags": (3, 3), "disclosure": "containsSyntheticMedia (Data API) / 'Altered or synthetic content' in Studio",
           "vertical": True},
    # TikTok
    #   upload via API: <= 10 min, 4 GB, H.264/H.265, 23-60 fps, 360-4096 px:
    #     https://developers.tiktok.com/doc/content-posting-api-media-transfer-guide  (verified)
    #   caption 2200 UTF-16 runes: https://developers.tiktok.com/doc/content-posting-api-reference-direct-post  (verified)
    #   is_aigc AI label: same page (verified)
    #   Creator Rewards pays only videos "longer than one minute": https://newsroom.tiktok.com/introducing-the-new-creator-rewards-program
    #     (newsroom + press; the support page was not readable). We require >= 61 s to be safe. UNVERIFIED exact boundary.
    "tiktok": {"name": "tiktok", "label": "TikTok", "max_s": 600, "max_bytes": 4 * GB, "caption": 2200, "tags": (4, 5),
               "payable_min_s": 61, "disclosure": "is_aigc / 'AI-generated content' toggle", "vertical": True},
    # Instagram Reels (Graph API ig-user/media):
    #   3 s - 15 min, 300 MB, caption 2200, 30 hashtags:
    #     https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/media  (verified)
    #   Reels > 3 min are not recommended to non-followers (Buffer/Kapwing citing Instagram) - UNVERIFIED, used as a warn.
    #   Reported Dec-2025 cut to 5 hashtags per post - UNVERIFIED (secondary sources disagree); we never use more than 5.
    "ig": {"name": "instagram", "label": "Instagram Reels", "min_s": 3, "max_s": 900, "reach_max_s": 180,
           "max_bytes": 300 * MB, "caption": 2200, "tags": (5, 5), "disclosure": "'AI info' label", "vertical": True},
    # Facebook Reels (Video API reels publishing): 3-90 s, >= 540x960, 24-60 fps fixed:
    #   https://developers.facebook.com/docs/video-api/guides/reels-publishing  (verified)
    #   max file size: not stated (UNVERIFIED; we warn above 1 GB). Caption 2200: UNVERIFIED (conservative, as publish.py).
    "fb": {"name": "facebook", "label": "Facebook Reels", "min_s": 3, "max_s": 90, "max_bytes": 1 * GB,
           "caption": 2200, "tags": (3, 3), "disclosure": "'AI info' label", "vertical": True},
    # X: 280 characters per post (well known; help.x.com returned 403 to our fetch).
    #   video 140 s / 512 MB for non-Premium accounts: UNVERIFIED (help.x.com/en/using-x/x-videos blocked).
    "x": {"name": "x", "label": "X", "max_s": 140, "max_bytes": 512 * MB, "caption": 280, "tags": (2, 3),
          "disclosure": None, "vertical": False},
}
ORDER = ["yt", "tiktok", "ig", "fb", "x"]
ALIASES = {"yt": "yt", "youtube": "yt", "shorts": "yt", "tiktok": "tiktok", "tt": "tiktok", "ig": "ig", "instagram": "ig",
           "reels": "ig", "fb": "fb", "facebook": "fb", "x": "x", "twitter": "x"}

# UI overlay bands on a 9:16 frame, as fractions of width/height. CONSERVATIVE ESTIMATES: no platform publishes
# pixel margins; these follow third-party safe-zone guides (e.g. https://reap.video/blog/short-form-video-safe-zones)
# and docs/research/content-studio.md ("leave the bottom ~20% and right ~10% clear"), plus the top status/search bar.
SAFE_BANDS = {
    "yt": {"top": 0.08, "bottom": 0.20, "right": 0.10},
    "tiktok": {"top": 0.08, "bottom": 0.20, "right": 0.12},
    "ig": {"top": 0.08, "bottom": 0.20, "right": 0.10},
    "fb": {"top": 0.08, "bottom": 0.20, "right": 0.10},
}
DEFAULT_BANDS = {"top": 0.08, "bottom": 0.20, "right": 0.10}

# hashtags that say nothing about the video or read as engagement bait / spam
SPAM_TAGS = set("""fyp foryou foryoupage fy fypage fypシ viral viralvideo viralvideos goviral trending trend explore explorepage
follow followme follow4follow f4f followforfollow like4like l4l likeforlike likeforlikes tagsforlikes instagood instadaily
xyzbca blowthisup shadowban reels reelsinstagram reelitfeelit shorts shortsfeed youtubeshorts tiktok tiktoktrend
capcut subscribe sub4sub giveaway free money""".split())

DISCLOSURE_TEXT = "Made with AI tools: synthetic voice and computer-generated animation."


def length_bucket(sec):
    if sec is None:
        return "unknown"
    for hi, name in ((30, "<30s"), (61, "30-60s"), (91, "61-90s"), (181, "91-180s"), (600, "3-10min")):
        if sec < hi:
            return name
    return "10min+"
