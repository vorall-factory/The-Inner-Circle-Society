"""Comment replies for The Inner Circle Society (separate from the video run).

python -m engine.comments            # answer new comments (posts replies)
python -m engine.comments --preview  # print the replies it would post, post nothing

Each run reads new comments, and Gemini sorts each one:
  reply - a normal viewer comment: a short, thoughtful reply in the channel's voice
  lead  - someone with an idea to build, or asking how to make an app/website/software: a warm reply that
          points them to voralltech.com, AND an email to you so you can follow up yourself
  flag  - business offers, complaints, people in distress, anyone wanting personal financial/legal advice:
          never answered, emailed to you
  skip  - spam, links, insults, nonsense
Its memory lives in comments.json in the Drive folder.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import traceback

import yaml

from . import google_io
from .gemini import ask

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PROMPT = """You manage the YouTube comments for "The Inner Circle Society", a channel about where work, money and the
world are heading: AI, AGI/ASI, UBI, new ways to make money, questioning yourself, and freedom as the new wealth.
Recent videos: {aired}
The channel's founder runs {vorall} ({url}), which builds apps, websites and software for people with ideas.

You reply as the channel: thoughtful, warm, a little philosophical, never preachy.

For each comment decide:
- "reply": a real viewer comment (their opinion, a story, agreement, disagreement, a question about the video's idea).
  Engage with what they actually said; sometimes ask a short question back to keep the conversation going.
- "lead": the person has an idea for an app, website, software or business they want to build, or asks how/who could
  build it, or asks for help making their idea real. Reply warmly and tell them the team at {vorall} does exactly that
  and they can reach out at voralltech.com. Write it like a helpful person, not an ad.
- "skip": spam, bots, links, self-promotion, insults, hate, sexual content, nonsense, or anything you're unsure about.
- "flag": business/collab/sponsor offers, complaints, copyright questions, anyone in distress, anyone asking for
  personal financial, investment, legal or medical advice about their own situation. Do NOT reply to these.

Reply rules:
- Same language as the comment. 5 to 35 words. One emoji at most.
- Never give personal financial or investment advice; talk about ideas, not "buy this".
- No links, except the plain text "voralltech.com" in "lead" replies only. Never ask them to subscribe.
- Never say you are AI or a bot. Never invent facts about the founder or the company.
- Vary openings: don't start most replies with "Thanks", "Glad", "Great" or "Appreciate".
- Every reply must be different from the others and from these recent ones: {recent}

Return JSON: {{"items": [{{"id": "...", "action": "reply|lead|skip|flag", "reply": "...", "why": "..."}}]}}

COMMENTS:
{comments}
"""

# OWNER RULE (all channels): easy to understand - every reply in plain everyday words.
PROMPT += ("\n\nEVERY REPLY: use simple everyday words that anyone understands on first read - even a person who "
           "never went to school. Short, clear sentences. Same warmth and care - simple words, not less effort.")



def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def _context(cfg: dict, state: dict) -> dict:
    aired = " | ".join(f'{h.get("title", "")}' for h in state.get("history", [])[-8:]) or "nothing yet"
    return {"aired": aired, "vorall": cfg["vorall"]["name"], "url": cfg["vorall"]["url"]}


def run(yt, cfg: dict, cs: dict, ctx: dict, preview: bool = False) -> dict:
    ccfg = cfg.get("comments", {})
    # OWNER RULE (all channels): comment replies run 3 times a week - Mon, Wed, Fri (New York days).
    # Locked here so a missing or blank setting can never turn it into "every day".
    days = [str(d).strip()[:3].title() for d in (ccfg.get("days") or ["Mon", "Wed", "Fri"])]
    tz_name = cfg.get("schedule", {}).get("timezone", "America/New_York")
    weekday = dt.datetime.now(dt.timezone.utc).astimezone(__import__("zoneinfo").ZoneInfo(tz_name)).strftime("%a")
    if days and weekday not in days and not preview:
        print(f"[comments] replies run on {', '.join(days)} only")
        return {}
    today = dt.datetime.now(dt.timezone.utc).astimezone(__import__("zoneinfo").ZoneInfo(tz_name)).date().isoformat()
    if cs.get("last_day") == today and not preview:
        print("[comments] already answered today")
        return {}
    limit = int(ccfg.get("max_per_run", 40))
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=30 * int(ccfg.get("backlog_months", 6)))
    if not isinstance(cs.get("handled"), list):
        cs["handled"] = []
    if not isinstance(cs.get("recent_replies"), list):
        cs["recent_replies"] = []
    handled = set(cs["handled"])
    recent_all = cs["recent_replies"]
    me = yt.channel()["id"]

    todo, page, pages = [], None, 0
    while len(todo) < limit * 2 and pages < 20:
        try:
            r = yt.comment_threads(me, page)
        except Exception as e:
            if "commentsDisabled" in str(e) or "404" in str(e):
                print("[comments] no comments available yet")
                return {}
            raise
        pages += 1
        old = False
        for th in r.get("items", []):
            top = th["snippet"]["topLevelComment"]["snippet"]
            when = dt.datetime.fromisoformat(top["publishedAt"].replace("Z", "+00:00"))
            if when < cutoff:
                old = True
                break
            if th["id"] in handled or top.get("authorChannelId", {}).get("value") == me:
                continue
            replies = th.get("replies", {}).get("comments", [])
            if th["snippet"].get("totalReplyCount", 0) > len(replies):
                replies = yt.thread_replies(th["id"])
            if any(c["snippet"].get("authorChannelId", {}).get("value") == me for c in replies):
                handled.add(th["id"])
                continue
            text = (top.get("textDisplay") or top.get("textOriginal") or "").strip()
            if text:
                todo.append({"id": th["id"], "video": th["snippet"].get("videoId", ""), "text": text[:500]})
        page = r.get("nextPageToken")
        if old or not page:
            break
    if not todo:
        print("[comments] nothing new to answer")
        if not preview:
            cs["last_day"] = today
        return {}

    titles = yt.video_titles(sorted({t["video"] for t in todo if t["video"]}))
    replied, flagged, leads, skipped = [], [], [], 0
    recent = recent_all[-40:]
    seen = {_norm(x) for x in recent_all[-300:]}
    for i in range(0, len(todo), 10):
        if len(replied) >= limit:
            break
        batch = todo[i:i + 10]
        listing = "\n".join(f'- id={c["id"]} | video="{titles.get(c["video"], "")}" | comment="{c["text"]}"' for c in batch)
        out = ask(PROMPT.format(recent=recent, comments=listing, **ctx), cfg.get("gemini_model", "gemini-flash-latest"))
        if not out:
            print("[comments] Gemini unavailable; will try next run")
            break
        by_id = {c["id"]: c for c in batch}
        items = out.get("items") if isinstance(out, dict) else out
        for it in items if isinstance(items, list) else []:
            if not isinstance(it, dict):
                continue
            c = by_id.get(it.get("id"))
            if not c:
                continue
            act, text = it.get("action"), str(it.get("reply") or "").strip()
            if act == "flag":
                flagged.append(c | {"why": it.get("why", ""), "title": titles.get(c["video"], "")})
                handled.add(c["id"])
                continue
            check = re.sub(r"voralltech\.com", "", text, flags=re.I) if act == "lead" else text
            bad = (not text or len(text) > 320 or re.search(r"https?://|www\.|\.(com|net|org|io)\b", check, re.I)
                   or _norm(text) in seen)
            if act not in ("reply", "lead") or bad:
                skipped += 1
                handled.add(c["id"])
                continue
            if len(replied) >= limit:
                break
            if preview:
                print(f"[comments] would reply to: {c['text'][:70]!r} -> {text!r}")
            else:
                try:
                    yt.reply(c["id"], text)
                except Exception as e:
                    print(f"[comments] reply failed ({e}); will retry next run")
                    continue
                handled.add(c["id"])
            replied.append((c["text"], text))
            if act == "lead":
                leads.append(c | {"reply": text, "title": titles.get(c["video"], "")})
            recent_all.append(text)
            recent.append(text)
            seen.add(_norm(text))

    cs["handled"] = sorted(handled)[-20000:]
    if not preview:
        cs["last_day"] = today
    cs["recent_replies"] = recent_all[-300:]
    print(f"[comments] replied {len(replied)} ({len(leads)} leads), flagged {len(flagged)} for you, skipped {skipped}")
    return {"replied": replied, "flagged": flagged, "leads": leads, "skipped": skipped}


def email_html(res: dict) -> str:
    if not res or not (res.get("flagged") or res.get("leads")):
        return ""
    link = lambda c: f"https://www.youtube.com/watch?v={c['video']}&lc={c['id']}"
    html = ""
    if res.get("leads"):
        html += "<p><b>🔥 Possible Vorall leads</b> (the bot replied and pointed them to voralltech.com; follow up yourself):</p><ul>" + "".join(
            f"<li><b>{c['title']}</b><br>“{c['text']}”<br>Bot replied: <i>{c['reply']}</i> — <a href='{link(c)}'>open</a></li>"
            for c in res["leads"]) + "</ul>"
    if res.get("flagged"):
        html += "<p>These comments need you (the bot did not answer them):</p><ul>" + "".join(
            f"<li><b>{c['title']}</b><br>“{c['text']}”<br><i>{c['why']}</i> — <a href='{link(c)}'>open</a></li>"
            for c in res["flagged"]) + "</ul>"
    return html


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--preview", action="store_true")
    args = p.parse_args()
    cfg = yaml.safe_load(open(os.path.join(ROOT, "config.yaml")))
    try:
        drive = google_io.Drive()
        folder = drive.ensure_folder(cfg["drive_folder"], "root")
        state = drive.read_json(folder, "state.json", {"history": []})
        cs = drive.read_json(folder, "comments.json", {"handled": [], "recent_replies": []})
        if not isinstance(cs, dict):
            cs = {}
        res = run(google_io.YouTube("YT_REFRESH_TOKEN"), cfg, cs, _context(cfg, state), preview=args.preview)
        if not args.preview:
            drive.write_json(folder, "comments.json", cs)
            html = email_html(res)
            if html:
                google_io.send_email(cfg["alert_email"], "Inner Circle Society: leads & comments for you", html)
    except Exception:
        err = traceback.format_exc()
        print(err)
        if not args.preview:
            try:
                google_io.send_email(cfg["alert_email"], "Inner Circle Society: comment replies FAILED", f"<pre>{err[-3000:]}</pre>")
            except Exception:
                pass
        raise SystemExit(1)


if __name__ == "__main__":
    main()
