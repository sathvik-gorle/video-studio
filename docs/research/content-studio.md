# Content Studio: research and design

Researched 2026-12-07. Companion to [shorts-money.md](shorts-money.md) (how it earns) and `docs/PUBLISHING.md` (platform APIs, being written).

## What the evidence actually supports

Most "algorithm" numbers online are vendor-blog folklore that repeat each other. Sorted by how well they are supported:

**Well supported (platform statements or large datasets)**
- Instagram: the head of Instagram named watch time, likes per reach and sends per reach as the top Reels signals (Jan 2025). The "sends count 3–5x" multiplier is not from Instagram. ([summary](https://keywordseverywhere.com/news/instagram-algorithm-updates/how-the-instagram-algorithm-works/))
- Instagram: Reels reach more non-followers than carousels, most of all for accounts under 10K; carousels win saves and comments. (Buffer, 4M posts: Reels +36% reach over carousels; [Buffer](https://buffer.com/resources/instagram-reach-engagement-analysis/), [Fanpage Karma](https://www.fanpagekarma.com/insights/instagram-format-reach/), [Metricool](https://metricool.com/instagram-trends/))
- YouTube: a Shorts "view" now counts every start or replay; `engagedViews` in the Analytics API is the old, stricter count. "Viewed vs swiped away" is shown in Studio; I could not confirm it is in the API. ([YouTube Analytics metrics](https://developers.google.com/youtube/analytics/metrics))
- TikTok: completion and watch time are named first by every source; TikTok publishes no weights. Search matters: on-screen text, spoken words and caption are indexed (claimed by guides, not confirmed by TikTok).
- All three want one 1080x1920 master. Each lays its own buttons over the right edge and bottom; published pixel margins disagree, so keep text and faces in a central box of about 900x1400 and leave the bottom ~20% and right ~10% clear. ([safe-zone guides](https://reap.video/blog/short-form-video-safe-zones))
- Self-hosted schedulers (Postiz, Mixpost) do not remove the hard part: every platform still needs your own developer app, and TikTok posts stay private until its audit. ([Postiz providers](https://docs.postiz.com/self-host/providers/overview), [TikTok provider notes](https://docs.postiz.com/providers/tiktok))

**Folklore (repeated, unsourced)** — retention thresholds ("65% under 30 s"), "70% completion to go viral", exact best lengths, "3–5 posts a week beats daily". Use as starting guesses only.

**Conclusion:** since nobody outside the platforms knows the weights, the winning design is a measurement loop: publish variants, pull our own numbers, and let the studio learn which hooks, lengths and styles hold viewers on each platform.

## Design

One **Content Studio** tab in the existing app. One finished video becomes a *release*:

1. **Variants per platform** from the same master: title/caption/hashtags to each platform's limits and search habits, cover frame, TikTok cut ≥ 61 s when the content supports it (its payout rule), Shorts/Reels cut tight, no watermarks, native upload each.
2. **Pre-flight checks**: hook in the first 2 s (speech starts < 0.5 s, on-screen text present), nothing important in the UI overlay zones, loudness, loop seam, dead time, originality/variation score against our last 30 uploads (YouTube's template rule), AI-content disclosure set.
3. **Derived assets**: carousel (6–8 stills + text) for Instagram saves, a text thread, a pinned comment, and "short from chapter" for long-form.
4. **Calendar and queue**: slots per platform, daily caps, status per item.
5. **Publish**: our own `studio publish` (YouTube by API; others by API once the user's app is approved, else a ready-to-post pack that opens the upload page).
6. **Analytics → learning**: pull per-video numbers (YouTube Analytics API; Instagram insights; manual paste fallback), compute hold rate, sends/saves per reach, and write lessons into `studio learn` so the directors change hooks, length and style.

**Not using Postiz:** it needs Docker, Postgres and Redis, is AGPL, and still requires the same per-platform developer apps. Our publisher is lighter and already knows the projects.

## What only the user can do
- Create the Google Cloud OAuth client and sign in to YouTube; apply for TikTok and Meta developer apps if full automation is wanted (approval can take weeks).
- Switch Instagram to a creator/business account linked to a Facebook Page (API requirement).
- Decide what goes public; uploads default to private.
