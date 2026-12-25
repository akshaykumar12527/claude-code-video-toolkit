# Thumbnails: what is known, and how sure anybody is

Read this before `/thumbnail`. It sorts what is said about YouTube thumbnails by how good the evidence is,
checked on 2026-12-11. Most advice on the subject is folklore; the short list that is not is at the top.

## What YouTube itself says (strong)

- **The thumbnail and the title are one thing.** YouTube tests them together and its guidance treats them as a pair: a searchable title for viewers who arrive by search, an intriguing one for browse. Don't spend the
  thumbnail repeating the title. ([tips](https://support.google.com/youtube/answer/12340300))
- **The measure is watch time, not clicks.** Studio's Test & compare (its help page now calls it A/B testing titles and thumbnails) picks its winner on watch time share. A
  thumbnail that wins the click and loses the viewer in ten seconds loses the test, so it has to promise what the
  video delivers. ([Test & compare](https://support.google.com/youtube/answer/16391400))
- **Click-through rate only compares within one traffic source.** Search gives fewer impressions at a higher rate,
  Home the reverse, and the rate falls as a video reaches more people. Half of all channels and videos sit between
  2% and 10%, and a video under 100 views swings wider.
  ([impressions and CTR](https://support.google.com/youtube/answer/7628154))
- **A test on little traffic rarely concludes.** Test & compare runs up to two weeks and often ends "inconclusive"
  for want of impressions; variants that look alike take longer. Test large differences.

## What studies say (mixed: correlational, and mostly from vendors selling a tool)

- **Faces.** One study of 300,000 standout videos found a face made no difference below about 200,000 subscribers
  ([1of10, 2026](https://1of10.com/blog/what-actually-makes-a-youtube-video-go-viral-in-2025)); another found
  faces on 69% of 500 breakout thumbnails from larger channels and said itself that this is what they used, not
  what caused it ([vidIQ, 2026](https://vidiq.com/research/youtube-thumbnail-study/)). In that one study a
  small channel did no worse without one.
- **Words.** The first study found thumbnails with text got about a fifth fewer views and that none, or under ten
  characters, did best. The second found text on 72% of breakouts, five words at the median. Fewer is the safer
  reading; nothing supports a fixed number.
- **Light and dark.** Brighter did better across all of YouTube in the first study, while developer tutorials are
  nearly all on dark grounds. Unsettled.

## Folklore (no data found)

Shocked faces, arrows and circles, "three words at most", a click-through target to aim for, fixed colour rules,
and the claim that a thumbnail gets twice the title's attention. Use any of them if it suits the picture. Don't
cite them as rules.

## What a search page in a tutorial niche looks like

Looked at on 2026-12-11: the top 16 results for a search naming two developer tools. None was a card of type
alone. About 14 showed the tools' logos, large. About 12 showed a face. Words ran two to four. The channels
without a face all showed something concrete: the finished render with two words over it, a real screenshot with
an arrow at the one number that matters, a prompt beside the video it made. This is what viewers choose between,
not a measurement of what they click.

## What to do

1. **Show the result.** A frame of the finished video, the real screen, the picture the tool made. A card of type
   is the one thing nobody else on the page is showing, and in the one study above that measured text, thumbnails with
   more of it had fewer views (a correlation, not a cause).
2. **Consider a tool cue** when viewers need one: its logo, large, or its name as the two words. A
   viewer who searched for a tool is checking that this video is about it. Ideogram cannot draw a real logo, so
   lay the real one on afterwards (an SVG or PNG from the tool's own press kit, under its terms).
3. **Let the title carry the search and the thumbnail carry the outcome:** a number, a cost, a time, the thing
   made. Never the title again.
4. **Give a series one constant and change the rest.** One recurring figure or frame (a character, a layout) so a
   returning viewer knows the channel, and a picture and ground that differ from the last episode's so two
   videos side by side are not taken for one.
5. **Judge it small, among its neighbours.** Scale it to 160 and 320 pixels wide and set it beside the thumbnails that
   rank for the search you want. If it disappears on a dark page, change its lightness, not its hue.
6. **Read the numbers by source.** Search click-through and watch time per impression say whether the thumbnail
   and title match the search. The overall rate mixes sources and says little.

## Testing with little traffic

- The YouTube Analytics API has refused thumbnail impressions and click-through when asked
  (`youtube_stats.py` reports it when it does). Get them from Studio: Analytics, Advanced mode, Content, with
  impressions and click-through rate by traffic source, exported.
- Telling a 4% rate from a 6% rate takes about 1,900 impressions for each variant (at the usual 5% significance and 80% power). A video with a few hundred
  impressions cannot settle anything alone.
- Run Test & compare on the two or three videos with the most impressions, with two variants that differ a lot (a
  text card against the result with the tool's logo), and expect "inconclusive".
- Treat comparisons across dates or episodes as exploratory. Topic and traffic can change too.
- Before any of it, the free check: both candidates on a mock of the search page, shown to a few people who would
  search for it, with one question: which would you click?

## Local comparison sheet

Start with two or three candidates and two real neighbouring videos. Use local files
you can review privately. If you only have earlier episodes, label the exercise a
series comparison. It cannot tell you what else ranks for a search.

Save this as `projects/NAME/thumbnail/review.json` beside the 16:9 images. Paths are
relative to the brief. Substitute actual titles and durations, including the neighbours.

```json
{
  "variants": [
    {"image": "room.png", "title": "How I lit a kitchen in Blender", "duration": "3:07"},
    {"image": "window.png", "title": "How I lit a kitchen in Blender", "duration": "3:07"}
  ],
  "neighbours": [
    {"image": "left.jpg", "title": "Lighting a night scene", "duration": "8:15"},
    {"image": "right.jpg", "title": "Three ways to soften shadows", "duration": "4:09"}
  ]
}
```

```bash
uv run tools/thumbnail_review.py projects/NAME/thumbnail/review.json projects/NAME/thumbnail/sheet.png
```

Open the PNG at 100%. The middle column follows brief order at 320 pixels, then
again at 160. The simulated duration and two lines of title approximate a dark feed.
The tool refuses to overwrite a sheet. Use a fresh name after edits. Use a .png output path. For titles
outside ASCII the tool tries common system fonts and warns if it cannot find
one covering the title. Pass `--font /path/to/font.ttf` to choose a local font.
Check the result on a phone too. Font coverage alone cannot guarantee correct
shaping or line breaks.

## Record the decision

Keep one row per period, video and traffic source in an ignored project file.
Record variant results separately when Studio provides them. Leave unavailable
fields blank. A video-wide CTR cannot tell you which variant earned a click.

```csv
start,end,video,source,variant,title,image,impressions,ctr,watch_time_share,early_retention,outcome,other_changes
```

Choose the question first. A text test keeps the same crop and title. A concept
test can change the whole image. A title and image test can only identify a pair.
Prefer a concurrent test when available. Compare Suggested with Suggested and
Search with Search. Track early retention to check the opening, and use the test's
watch time result to decide. For Shorts, review the opening and feed behaviour
separately. Record an inconclusive test as such. Avoid attributing a change in
audience mix, topic or season to the artwork.
