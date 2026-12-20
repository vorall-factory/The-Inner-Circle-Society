"""Finds today's topic.

1. Searches YouTube for recent videos on the channel's themes and keeps those with 200k+ views
   (proof that people want the subject right now).
2. Gemini picks ONE topic for today from that list: a fresh, original angle in one of the channel's
   pillars, never a copy of someone's video and never a repeat of what this channel already covered.
"""
from __future__ import annotations

import datetime as dt

from .gemini import ask

PROMPT = """You are the head of content for the YouTube channel "{channel}".
The channel makes calm, thought-provoking explainer videos (hand-drawn stick-figure illustrations, big captions,
one narrator) for people who want to see work and money differently and prepare for what's coming.

Content pillars (keep the channel balanced across them):
{pillars}

How often each pillar was used in the last 14 videos: {pillar_counts}

Videos this channel already made (never repeat the same topic or angle):
{done}

Videos from OTHER channels that are doing well right now (views in the last {days} days). Use them only as
evidence of what the audience is hungry for. Never copy a title, script, structure or claim from them:
{popular}

Pick ONE topic for today's ~{minutes}-minute video. It must:
- sit in one pillar (prefer the least used ones when a strong topic exists there),
- be proven by demand (similar subjects above have 200k+ views),
- have an original angle this channel can own: a question that makes people stop and think about their own life,
- be honest: no get-rich-quick promises, no specific investment advice, nothing that needs facts we can't be sure of.

Also decide whether a short, natural mention of {vorall} ({pitch}) would genuinely help this viewer.
It fits when the video is about building something, starting a business, creating with AI/tech, side projects,
having an idea, owning your future. It does not fit pure mindset, economy news or fear-of-AI topics.

Return JSON:
{{"topic": "...", "angle": "the single idea the video argues, 1-2 sentences", "pillar": "the pillar, short name",
  "working_title": "...", "audience_question": "the question the viewer is secretly asking",
  "inspired_by": ["video id", "..."], "why_now": "...", "vorall_fit": true/false, "vorall_how": "..."}}
"""

PILLAR_SHORT = ["AI & work", "AGI/ASI", "UBI & economy", "New money", "Question yourself", "Freedom", "Build your idea"]


_PILLAR_WORDS = [("AGI/ASI", ["agi", "asi", "superintelligence", "general intelligence"]),
                 ("UBI & economy", ["ubi", "basic income", "economy", "recession", "inflation"]),
                 ("Build your idea", ["build", "idea", "app", "startup", "creator", "product"]),
                 ("Freedom", ["freedom", "anywhere", "location", "remote", "time"]),
                 ("Question yourself", ["question", "mindset", "yourself", "habit", "stuck", "self"]),
                 ("New money", ["money", "income", "hustle", "earn", "business", "side"]),
                 ("AI & work", ["ai", "job", "work", "career", "automation", "skill"])]


def pillar_name(raw: str) -> str:
    """Gemini's pillar text -> one of the 7 fixed names (keeps playlists and balance counts clean)."""
    r = str(raw or "").strip()
    for p in PILLAR_SHORT:
        if r.lower() == p.lower():
            return p
    low = r.lower()
    for name, words in _PILLAR_WORDS:
        if any(w in low.replace("&", " ").split() or w in low for w in words):
            return name
    return "AI & work"


def gather(yt, cfg: dict, run_n: int) -> list[dict]:
    tc = cfg["topics"]
    qs = tc["queries"]
    k = int(tc.get("searches_per_run", 4))
    start = (run_n * k) % len(qs)
    picks = [qs[(start + i) % len(qs)] for i in range(k)]
    after = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=int(tc.get("lookback_days", 120)))
             ).strftime("%Y-%m-%dT%H:%M:%SZ")
    seen, out = set(), []
    for q in picks:
        try:
            for v in yt.search_popular(q, after, 50):
                if v["id"] not in seen:
                    seen.add(v["id"])
                    v["query"] = q
                    out.append(v)
        except Exception as e:
            print(f"[topics] search '{q}' failed: {str(e)[:160]}")
    lo, hi = int(tc.get("min_views", 200000) or 0), int(tc.get("max_views", 0) or 0)   # hi 0 = no upper limit
    ok = lambda n: n >= lo and (not hi or n <= hi)
    inside = [v for v in out if ok(v["views"])]
    print(f"[topics] {len(inside)} of {len(out)} videos have {lo:,}+{f' to {hi:,}' if hi else ''} views "
          f"({len(picks)} searches: {picks})")
    if len(inside) < 5:                      # too few in range: use the closest ones instead
        inside = sorted(out, key=lambda v: 0 if ok(v["views"]) else
                        (lo - v["views"] if v["views"] < lo else v["views"] - hi))[:20]
    inside.sort(key=lambda v: v["views"], reverse=True)
    return inside[:45]


def choose(cfg: dict, history: list[dict], popular: list[dict], model: str) -> dict:
    ch = cfg["channel"]
    recent = history[-14:]
    counts = {p: sum(1 for h in recent if h.get("pillar") == p) for p in PILLAR_SHORT}
    done = "\n".join(f'- {h.get("title", "")} ({h.get("topic", "")})' for h in history[-120:]) or "- nothing yet"
    pop = "\n".join(f'- id={v["id"]} | {v["views"]:,} views | "{v["title"]}" ({v["channel"]}, {v["published"]})'
                    for v in popular) or "- (search unavailable today: rely on what you know is in demand)"
    pillars = "\n".join(f"- {PILLAR_SHORT[i] if i < len(PILLAR_SHORT) else 'Other'}: {p}" for i, p in enumerate(ch["pillars"]))
    out = None
    for attempt in range(3):                       # Gemini can be busy or answer in the wrong shape: ask again
        out = ask(PROMPT.format(channel=ch["name"], pillars=pillars, pillar_counts=counts, done=done, popular=pop,
                            days=cfg["topics"].get("lookback_days", 120), minutes=cfg["schedule"]["minutes"],
                            vorall=cfg["vorall"]["name"], pitch=cfg["vorall"]["pitch"]), model, temperature=1.0)
        if isinstance(out, list):                  # the 'lite' fallback model sometimes wraps the answer in a list
            out = next((x for x in out if isinstance(x, dict) and x.get("topic")), None)
        if isinstance(out, dict) and not out.get("topic"):       # ...or inside one extra key
            out = next((v for v in out.values() if isinstance(v, dict) and v.get("topic")), out)
        if isinstance(out, dict) and out.get("topic"):
            break
        print(f"[topics] no usable topic from Gemini (try {attempt + 1} of 3) - asking again")
    if not isinstance(out, dict) or not out.get("topic"):
        raise RuntimeError("Gemini did not choose a topic")
    out["pillar"] = pillar_name(out.get("pillar"))
    out["popular_examples"] = [{"title": v["title"], "views": v["views"], "id": v["id"]}
                               for v in popular if v["id"] in set(out.get("inspired_by") or [])][:5]
    print(f"[topics] today: {out['topic']}  [{out.get('pillar')}]  vorall_fit={out.get('vorall_fit')}")
    return out
