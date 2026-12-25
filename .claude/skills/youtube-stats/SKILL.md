---
name: youtube-stats
description: How published videos are doing on YouTube, and what to learn from it. Views, likes, comments and subscribers per video, plus watch time, retention, engaged views, traffic sources (Shorts feed, search, external) and the search terms that found each video with the Analytics scope, saved as snapshots so trends show; GitHub traffic beside it to see whether YouTube sends people to the repo. Use when asked how a video or the channel is doing, which title, cover or genre worked, whether to make more of something, or for a weekly stats check.
---

# YouTube stats

```bash
uv run --extra youtube tools/youtube_stats.py --account personal                 # every upload, newest first
uv run --extra youtube tools/youtube_stats.py --account personal --video 1hyDgC5Qg_o e4HW-tvi8-8 --since 7d
uv run --extra youtube tools/youtube_stats.py --account personal --github --json  # plus repo referrers
```

Each run saves a snapshot to `_internal/.youtube/stats/<account>/` and reports the change since the last one, so a
daily or weekly run is the trend. `--no-save` for a look without a snapshot.

## Setup

It reuses the token `youtube_upload.py --auth --account NAME` cached, so views, likes and comments work at once.
Watch time, retention, engaged views, traffic sources and search terms need the YouTube Analytics API:

1. Google Cloud Console, the uploader's project: **APIs & Services → Library → YouTube Analytics API → Enable**.
2. **OAuth consent screen → Data access → Add or remove scopes**: add
   `https://www.googleapis.com/auth/yt-analytics.readonly`. It is a sensitive scope, the same class as the
   `youtube` scope the uploader already has, so the consent screen should behave as it did at the first login.
3. `uv run --extra youtube tools/youtube_stats.py --auth --account personal`: one consent that asks for the upload
   scopes and Analytics together and replaces the cached token, so the uploader keeps working.

Impressions and click-through rate are asked for separately: the metrics reference lists them, but the API has
refused them in the past. When it refuses, the report says so; Studio still shows them (Analytics, Advanced
mode, Content, exported by traffic source). Click-through only compares within one traffic source, and a video
with a few hundred impressions cannot tell one thumbnail from another: `docs/thumbnails.md` has what is known
about thumbnails and how to test on little traffic.

## Reading it

- **A Short lives or dies in the feed.** Traffic source `SHORTS` is the feed; `YT_SEARCH`, `EXT_URL` (links from
  the README, chat) and `SUBSCRIBER` are the rest. A Short with views only from `EXT_URL` was never pushed by the
  feed: change the cover frame and first second, not the title.
- **A Short's views stay on the Short unless it points somewhere.** Compare its views with the long video's and
  with `youtube.com` in the repo referrers. Give it a way on: the long video as its related video (set by hand in
  Studio; `youtube_upload.py` says when), and the link in its description and a pinned comment.
- **Average view percentage is the Short's real score.** Over 100% means people loop it. Under ~50% on a 60-90 s
  Short means the hook or the middle lost them; check where with Studio's retention graph.
- **Long videos: impressions × CTR × view duration.** A low CTR is the title or thumbnail; a short duration is the
  opening.
- **Engaged views say whether anyone watched.** A Short's views count every swipe that started it; engaged views
  count the ones that stayed past the first seconds. A Short with 100 views and 25 engaged was mostly swiped past.
- **Search terms are for long videos.** The report lists the terms that found a video (`searched for:`). On a long
  video they say what people look for: name the tool or the problem they typed, not your own product, in the
  title. On a Short they are mostly unrelated searches, since YouTube shows Shorts in results for almost anything;
  don't read them. YouTube leaves out terms few people typed, so the terms shown cover only part of the search
  views, and a video with a handful of search views often shows none.
- **YouTube lags.** Analytics is 1-2 days behind, and a new Short's first 48 hours are the feed testing it; judge
  after a week.
- **The repo is the goal.** `--github` shows the last 14 days of repo referrers; `youtube.com` appearing there is
  the signal that a video sends people to the toolkit.

## Before the next Short

What the numbers above point at is nearly always the opening. Three things to settle while planning, each of
which `qc.py --render` then measures on the finished file (and `--layout` for the text):

- **The first 2 seconds.** Start on the action: movement, a strong picture or a line already being said. Cut the
  lead-in, the establishing shot and any pause before the first word.
- **Text from the first frame.** A short line that says what the viewer gets by staying. Frame 0 is also the
  cover, so the same line sells the video in a grid.
- **Something new every few seconds.** A cut, a push in, a new piece of text. The check reports how long the
  first shot runs and warns past 5 s.

Treat these as defaults to depart from on purpose, and let the retention graph say whether the departure
worked: a slow opening that people watch through is a finding worth writing below.

## What has worked on Shorts

Findings, not numbers: write each as what changed and what happened, with the dates, once there is a week of data.

- 2026-11-08, baseline: You're On Mute (`1hyDgC5Qg_o`) and The Great Return (`e4HW-tvi8-8`) public for about a
  day, 1 and 0 views; channel 26 subscribers. The repo got ~10k unique visitors in 14 days, mostly from Google,
  none from YouTube yet.
- 2026-12-11, a month in (53 subscribers): the feed pushes a Short with a character in it (the 3D teaser 1,161
  feed views at 52% watched, the character Short 305) and gives a how-to Short cut from a chapter 10 to 110. A
  chapter Short whose first line is a question the viewer already has ("Why not just record your product demo?")
  was watched 186% of its length; ones that open on a statement ("Change one file...", "Five steps...") lost
  people in the first seconds (12 to 18%). Long how-to episodes find viewers through search (the Modal setup
  episode: 40 of 96 views), not the feed. Videos embedded on the site get their views there (`EXT_URL`). Still
  no YouTube referrals to the repo.
- 2026-12-11, search terms (window 1 Nov to 11 Dec): the Modal episode was found by "modal", "soulx-flashhead",
  "modal ai" and "modal.com", the names of the service and a model it runs, and got 42 of its 92 views from
  search. Episodes titled after the toolkit or after Claude Code in general got fewer (23 for the first, 5 and 7 for the next two). One video is a direction, not proof. What search
  found otherwise was the name of a tool beside Claude: "blender claude", "remotion claude code", "claude code 3d
  animation". Four chapter Shorts per episode did no harm (the fourth was often the best; the feed picks which
  Short to test, with no pattern by position) but earned little: 15 made 506 views, median 19, no subscribers.
