# The Inner Circle Society engine

A YouTube channel that runs itself: one 8–10 minute video every day at 5 AM (New York), plus a vertical Short
2 hours later (7 AM), and daily replies to comments. Separate engine: its own repo, settings and Drive folder.

## What one daily run does (GitHub Actions, free)
1. **Finds the topic.** Searches YouTube for recent videos on the channel's themes (AI and work, AGI/ASI, UBI,
   new ways to make money, questioning yourself, freedom as the new wealth, building your idea) and keeps those
   with **200k–1M views**. Gemini picks one subject the audience is hungry for and gives it an original angle,
   balanced across the pillars and never a repeat. Other creators' videos are used as proof of demand only; nothing is copied.
2. **Writes the video.** ~1,350 words split into ~60 illustrated scenes, 4–6 chapters, a comment question
   in the middle and a subscribe line at the end. Also writes the Short, the thumbnail words, the description, hashtags and tags.
3. **Draws it in code.** Hand-drawn stick figures on cream paper with one big serif caption per scene and the
   key words underlined in red (`engine/draw.py`, `engine/render.py`). Every drawing appears complete (it fades
   in whole, never half-drawn); about 1 in 4 keeps moving (walking, a chart growing, a clock spinning...).
   Three safety layers: every figure is checked at every half second of its scene (head, body, arms, legs,
   all inside the picture) and a moving scene that fails is made still or swapped for a safe drawing; only
   whole sketches are ever drawn; and real frames of every scene are inspected while the video is made.
   If anything still fails, the run stops and emails you instead of posting a broken video.
4. **Narrates it** with Kokoro's **Fenrir** voice (`am_fenrir`).
5. **Uploads** it scheduled, with chapters in the description, the thumbnail, a playlist per pillar, the Short,
   and emails you a report.

## Vorall Technologies
- A spoken mention inside the video happens **only when the topic fits** (building something, starting a business,
  creating with tech) and **at most 3 times in any 7 days** (`vorall.max_in_video_per_week`). It sits near the end,
  as a helpful tip, never as an ad break. Then the description also leads with the Vorall pitch and link.
- Every other video gets one short line at the bottom of the description (`vorall.description_footer`).
- Comments: when someone says they have an idea to build or asks who could build an app/website, the bot replies
  warmly pointing them to voralltech.com **and emails you the lead** so you can follow up personally.

## Comment replies
`.github/workflows/comments.yml` runs every day at 6:53 PM New York but only replies on Mon, Wed and Fri (`comments.days` in config.yaml). It answers viewers in the channel's voice,
emails you leads and anything it should not answer (business offers, people in distress, personal money advice).
Run it by hand with **preview** ticked to see the replies without posting. Memory: `comments.json` in the Drive folder.

## Run it by hand
Actions → "Inner Circle Society daily video" → Run workflow →
`test` (preview, no upload: the first 90 s of the video + the full Short + thumbnail + texts, in the run's Artifacts),
`publish_now`, `normal`, or `check` (tests every connection for real: YouTube channel, topic search, Drive, Gemini, and sends you a test email).

## Secrets (Settings → Secrets and variables → Actions)
| Secret | What |
|---|---|
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | the same Vorall OAuth client the other engines use |
| `DRIVE_REFRESH_TOKEN` | jimmy@voralltech.com: Drive (state files) + Gmail send (reports) |
| `YT_REFRESH_TOKEN` | made in the OAuth Playground, signed in and **The Inner Circle Society channel selected**; scopes `youtube.upload`, `youtube`, `youtube.force-ssl` |
| `GEMINI_API_KEY` | this bot's **own** Gemini API key (not shared with the other engines) |

## Settings
`config.yaml`: publish time, video length, voice, the search phrases used to find topics, the content pillars,
the Vorall pitch and limits. Edit on GitHub (pencil icon → Commit).

## YouTube API limits
All the bots on the "DFZ Engine" Google Cloud project share its YouTube limits, which Google now counts
separately: **100 video uploads a day**, **100 searches a day**, and 10,000 other requests a day.
Uploads are far from the limit. Searches are the one to watch: this bot uses 4 a day to find topics
(`topics.searches_per_run`), and the content factory also searches. If topic searches start failing,
lower `searches_per_run`; the bot still picks a topic without them.
