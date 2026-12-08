# Publishing finished videos (`studio publish`)

Research date: 2026-12-07. Platform rules change often. Each claim below links to the page it came from, and
anything I could not confirm is marked **unconfirmed**. Nothing in this layer has uploaded to a real platform.
It was built and tested against a local mock server (`engine/tests/test_publish.py`).

## Commands

```
studio publish queue add <project> [--platforms youtube,tiktok,ig,...] [--when ISO|next-slot] [--privacy private|unlisted|public] [--no-llm]
studio publish queue list [--json] | remove <id|project> [--force] | retry <id> | done <id> [--url URL]
studio publish meta <project> [--refresh] [--llm local|off] [--json]
studio publish pack <project> [--out DIR]
studio publish run [--dry-run] [--limit N]
studio publish connect youtube [--client-file ~/Downloads/client_secret_....json]
studio publish unattended on|off
studio publish status
```

- **queue add** pins the exact file by sha256 and stores a snapshot of that platform's metadata. If the file
  changes afterwards, the upload is refused. A file already in the upload ledger for that platform is never queued again.
- **meta** writes metadata with the local Ollama model through `director.llm.get_backend("local")`, using the fast role.
  The script is passed to the model as data, not as instructions. Each field is checked: if it contains a capitalised
  name or brand that the video's own title or script does not contain, or a clickbait or overclaiming phrase, that
  field falls back to a template built from the title and the first sentences of the script. Hashtags must be words
  from the script, or come from a short list of generic tags. Platform length limits are applied afterwards. Every
  caption ends with: *"Made with AI tools: synthetic voice and computer-generated animation."* Metadata is saved under
  `~/VideoStudio/publish/meta/`.
- **pack** writes `~/VideoStudio/publish/packs/<project>/`. The folder holds the mp4, `cover.png`, `captions.srt`,
  `<platform>.txt` and `<platform>-pinned-comment.txt` files, `meta.json`, and a `README.txt` with the upload page and
  the AI-label toggle for each platform.
- **run** handles due items:
  - YouTube is uploaded by API.
  - Every other platform gets a pack, and the item moves to `needs-user` with the upload page URL. After you post it,
    run `queue done <id> --url …`.
  - Item states are `queued`, `uploading`, `uploaded`, `failed` and `needs-user`.
  - Transient errors are retried with backoff: 2, 4, 8, … minutes, capped at 6 h, for up to 5 attempts.
  - Quota errors mark the item `failed` with a clear message. After the quota resets, run `queue retry <id>`.
  - Auth errors mark the item `needs-user` and ask you to reconnect.
- **Caps and slots**: the default is 3 posts per day per platform. Packs handed to you count towards it. The default
  slots are 09:00, 13:00 and 18:00 local time. `--when next-slot` picks the next free slot on a day that is under its cap.

`~/VideoStudio/prefs.json` keys, all optional, and only you should set them:

```json
{"publish": {"default_privacy": "private", "daily_cap": {"youtube": 3, "tiktok": 2}, "slots": ["09:00", "18:00"],
             "platforms": ["youtube"], "unattended": false}}
```

## Safety model

- **Secrets.** The OAuth client and token live in `~/VideoStudio/.secrets/`. The directory is 0700 and each file
  is 0600. A token file with looser permissions is refused. The secrets directory is also refused if it would sit
  inside the repo or inside `projects/`.
  - Secrets are never put in argv. `--client-file` takes a path to the JSON file you downloaded, which is copied into
    `.secrets` and can then be deleted.
  - Secrets are never printed or logged, and HTTP error text is redacted.
  - Bearer tokens are only sent over HTTPS to `*.googleapis.com` / `*.google.com` hosts. The one exception is
    `127.0.0.1` mock servers in tests. The resumable upload session URL is checked against the same allowlist.
- **People only.** `connect`, `unattended` and a real `run` (without `--dry-run`) refuse in two cases: when
  `STUDIO_AGENT` is set, or when stdin or stderr is not a TTY. They reuse `studio._has_tty()`.
  - `bin/vs` exports `STUDIO_AGENT=1`, so neither director can publish.
  - `publish` is deliberately **not** in the headless allowlist in `bin/vs`.
- **Privacy defaults.**
  - Uploads are `private` unless one of these holds: you passed `--privacy public` (or `unlisted`) for that item at
    a terminal, or you set `publish.default_privacy` yourself.
  - A non-terminal `queue add` that asks for public, or gives an explicit time, is downgraded to private / next-slot.
    `run` re-checks this.
  - `selfDeclaredMadeForKids=false` and `containsSyntheticMedia=true` are always sent.
- **Unattended (scheduled) posting** is off by default. It needs **both** of these:
  1. `"publish": {"unattended": true}` in `prefs.json`;
  2. `studio publish unattended on`, run by you in Terminal. This writes `.secrets/unattended.json`, so an agent
     that can only edit `prefs.json` cannot switch it on.

  `STUDIO_AGENT` still refuses even when both are set. An example LaunchAgent is in
  `docs/com.videostudio.publish.plist.example`. Nothing installs or loads it; the steps are in the file.
- The upload ledger (`~/VideoStudio/publish/ledger.json`, 0600) maps `platform:sha256` to the remote id and URL.
  An item interrupted mid-upload keeps its session URI. The next `run` asks YouTube for the session's status before
  doing anything else, so an upload that finished just before a crash is recorded, not repeated.

## YouTube: automatable today (Data API v3)

What the docs say:
- **Upload**: `videos.insert` with the resumable protocol: `POST …/upload/youtube/v3/videos?uploadType=resumable`,
  then `PUT` chunks with `Content-Range`. A `308` reply carries a `Range` header with the bytes received. `5xx`
  errors are retried with backoff, and `404` means the session expired.
  [resumable guide](https://developers.google.com/youtube/v3/guides/using_resumable_upload_protocol) ·
  [videos.insert](https://developers.google.com/youtube/v3/docs/videos/insert)
- **Quota**: since the 2026-06-01 change, `videos.insert` uses its own quota bucket: **1 unit per call, 100 uploads
  per day and 100 per minute per project** by default. This replaces the old 1,600 units out of a 10,000-unit pool.
  [videos.insert](https://developers.google.com/youtube/v3/docs/videos/insert) ·
  [revision history](https://developers.google.com/youtube/v3/revision_history)
- **Scope**: `https://www.googleapis.com/auth/youtube.upload`, the narrowest scope that allows uploads. It is the
  only scope we request.
- **Unverified projects**: on **2026-11-02** YouTube reversed the 2020-07-28 rule. Uploads from unverified API
  projects are *no longer* locked to private until an audit.
  [revision history](https://developers.google.com/youtube/v3/revision_history) ·
  [videos resource, `status.privacyStatus`](https://developers.google.com/youtube/v3/docs/videos)
  The default is still private.
- **Field limits**: title ≤100 characters, description ≤5000 characters, neither may contain `<` or `>`, and tags
  ≤500 characters combined. `status.publishAt` is only allowed while the video is `private` and has never been
  published. Our scheduled public posts are therefore uploaded `private` with `publishAt`, and YouTube flips them to
  public at that time even if the Mac is asleep. `status.containsSyntheticMedia` is the altered/synthetic disclosure
  (added 2024-10-30). `status.selfDeclaredMadeForKids` is the made-for-kids declaration.
  [videos resource](https://developers.google.com/youtube/v3/docs/videos)
- **Shorts**: a square or vertical video **up to 3 minutes** (uploaded since 2024-10-15) is classified as a Short.
  The API has no separate Shorts flag. `meta` also adds a `shorts` tag.
  [3-minute Shorts](https://support.google.com/youtube/answer/15424877)
- **OAuth for an installed app**: loopback redirect `http://127.0.0.1:<random port>` with PKCE S256. A desktop
  client's secret "is not treated as a secret".
  [OAuth for installed apps](https://developers.google.com/identity/protocols/oauth2/native-app)
  A project whose consent screen is **External + Testing** gets refresh tokens that **expire after 7 days**.
  [OAuth overview](https://developers.google.com/identity/protocols/oauth2) Either reconnect weekly, or publish the
  consent screen; the `youtube.upload` scope may then require Google's verification.

Defaults we send are `privacyStatus: private`, `selfDeclaredMadeForKids: false` and `containsSyntheticMedia: true`.
The category is 27 (Education) for lecture, paper, slides and explainer videos, and 24 (Entertainment) for shorts.

### Connect YouTube (you do this, once)
1. Go to https://console.cloud.google.com/ and create a project, for example "video-studio-uploads".
2. In **APIs & Services → Library**, enable **YouTube Data API v3**.
3. In **Google Auth Platform / OAuth consent screen**, choose user type **External**. Fill in the app name and
   your email, and add yourself under **Test users**. You can add the scope `.../auth/youtube.upload`.
4. In **Credentials → Create credentials → OAuth client ID**, choose application type **Desktop app**, then
   **Download JSON**.
5. In Terminal (not through Claude or `vs`):
   `~/VideoStudio/bin/studio publish connect youtube --client-file ~/Downloads/client_secret_XXXX.json`
   Sign in in the browser that opens and pick the channel. Afterwards, delete the downloaded JSON.
6. Run `studio publish status`. It should say *connected*.
7. Try it: `studio publish queue add <project>` (private by default), then `studio publish run`. Check the
   video in YouTube Studio.
8. While the consent screen is in Testing, run step 5 again (without `--client-file`) about once a week.

Unconfirmed:
- Whether "Testing"-status projects keep the 7-day refresh token for the `youtube.upload` scope in every case.
- Whether YouTube still reviews API-uploaded videos from unaudited projects differently in other ways.
- The exact wording of the "altered content" label shown for animated (non-realistic) videos. YouTube's own
  description of the field targets *realistic* synthetic content; we set it anyway, as asked.

## TikTok: pack + manual post (adapter stub)

- **Content Posting API**: there are two modes. **Direct post** (`POST /v2/post/publish/video/init/`, scope
  `video.publish`) supports `post_info.is_aigc` (the AI-generated label), `privacy_level`, `disable_comment` and
  `brand_content_toggle`. **Upload to inbox / draft** (`POST /v2/post/publish/inbox/video/init/`, scope
  `video.upload`) sends the video to the creator's inbox, where they finish the post in the app. Limits are 6
  requests per minute per token, and at most 5 pending inbox shares per 24 hours.
  [direct post](https://developers.tiktok.com/doc/content-posting-api-reference-direct-post) ·
  [upload to inbox](https://developers.tiktok.com/doc/content-posting-api-reference-upload-video)
- **Unaudited clients** are restricted to `SELF_ONLY` (private) posts. They may only post to accounts that are
  themselves set to private, and to at most 5 users per 24 hours. Direct post has a posting cap of about 15 posts
  per day per creator. The required UX includes a privacy dropdown with **no default**, a preview, explicit consent,
  and no added watermarks. [content sharing guidelines](https://developers.tiktok.com/doc/content-sharing-guidelines)
- **Why it is a stub**: you need a registered TikTok developer app with the Content Posting product approved. The
  docs **do not say** whether inbox upload works for an unaudited personal app, so `TikTokInboxAPI` in
  `engine/ext/publish.py` is a stub that records this reason. Today `run` makes a pack and marks the item
  `needs-user` with https://www.tiktok.com/tiktokstudio/upload. In the app, turn on **"AI-generated content"**.
- **To automate later**: register at developers.tiktok.com, add Login Kit and Content Posting, request
  `video.upload` (and `video.publish` if you want direct post), and pass the audit if you want public posts.
  Then implement `upload()` in `TikTokInboxAPI` and return it from `platforms()`.

## Instagram Reels: pack + manual post

- Publishing goes through the Instagram Graph API. It needs an Instagram **professional** account and a Meta app
  with `instagram_business_basic` + `instagram_business_content_publish` (Instagram Login) or
  `instagram_basic` + `instagram_content_publish` + `pages_read_engagement` (Facebook Login).
  [content publishing](https://developers.facebook.com/docs/instagram-platform/content-publishing/)
- Media **must be on a publicly reachable server** (`video_url`) when you publish. The flow is: create a container
  with `POST /<IG_ID>/media` and `media_type=REELS`, poll `status_code` (once a minute for up to 5 minutes), then
  `POST /<IG_ID>/media_publish`. The AI label is `is_ai_generated=true`.
- The rate limit is listed as 100 API-published posts per 24 hours. Another section of the same page says 50, so
  this is **unconfirmed** and the page itself is inconsistent.
- **Not automatable from a personal Mac without extra infrastructure**: you would need public hosting for the mp4
  (for example a pre-signed S3 or R2 URL) and a Meta app. Whether a personal app needs App Review for Advanced
  Access to publish to your own account is **unconfirmed**. For now, use the pack, post it in the app, and turn on
  **AI info**.

## Others (pack + manual post)

| Platform | API status | Source |
|---|---|---|
| Facebook Reels | Reels Publishing API (`/page-id/video_reels`, start → upload to rupload.facebook.com → finish). **Pages only**, 30 API posts per 24 h. Needs a Meta app with Page permissions. | [Reels Publishing API](https://developers.facebook.com/docs/video-api/guides/reels-publishing) |
| X | v2 chunked media upload (`/2/media/upload/initialize` → `append` → `finalize`, category `tweet_video`), then create a post. Requires a developer account; **current pricing unconfirmed**. | [chunked upload](https://docs.x.com/x-api/media/quickstart/media-upload-chunked) |
| Pinterest | v5 `POST /v5/media` → upload → create a Pin with `media_id`. Needs an approved app. Video Pins are reportedly unavailable in sandbox (**unconfirmed**, third-party source). | [Pinterest docs](https://developers.pinterest.com/docs/content/update/) |
| LinkedIn | Videos API (replaces Assets) + Posts API with `w_member_social`. | [Videos API](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/videos-api) |
| Snapchat Spotlight | No public posting API found. The Public Profile API covers metadata and stats. | [Public Profile API](https://developers.snap.com/api/marketing-api/Public-Profile-API/Introduction) |

The upload page URLs in the packs (TikTok Studio, facebook.com/reels/create, x.com/compose/post, Pinterest pin
creation tool, my.snapchat.com) are best-effort and **unconfirmed**; the platforms move them. The caption limits we
apply are TikTok 2200, Instagram 2200 (30 hashtags), X 280 and LinkedIn 3000 characters. Facebook (2200), Pinterest
(500) and Snapchat (160) are **conservative guesses**, not documented figures.

## Disclosure settings we set

| Platform | Setting |
|---|---|
| YouTube (API) | `containsSyntheticMedia: true`, `selfDeclaredMadeForKids: false`, plus the disclosure line in the description |
| TikTok | pack README: turn on "AI-generated content" (API field `is_aigc` once an adapter exists) |
| Instagram | pack README: turn on "AI info" (API field `is_ai_generated`) |
| All others | disclosure line in the caption (X: "(AI-made)") |
