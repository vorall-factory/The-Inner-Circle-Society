"""Writes the video: narration split into illustrated scenes, plus the Short, thumbnail and YouTube texts."""
from __future__ import annotations

import re

from .draw import SCENE_HELP, SCENES
from . import plain, voices
from .gemini import ask

PROMPT = """You write videos for the YouTube channel "{channel}".
Style: like the best "animated explainer" channels: one calm, confident male narrator speaking directly to the viewer,
simple hand-drawn stick-figure illustrations on cream paper, and ONE big caption on screen per scene
(a short punchy line from what he is saying, with 1-3 key words underlined in red).

TODAY'S TOPIC: {topic}
ANGLE: {angle}
PILLAR: {pillar}
THE VIEWER'S QUESTION: {question}
Popular videos that prove demand (inspiration only, never copy them): {examples}

Write a ~{minutes}-minute video: {words_lo}-{words_hi} words of narration in total, split into {scenes_lo}-{scenes_hi} scenes.

STRUCTURE
1. Hook (first 3-4 scenes, under 25 seconds): open with a question or a surprising truth that makes the viewer stop
   and think about THEIR OWN life. No "welcome to the channel", no "in this video". Then promise what they'll understand.
2. 4-6 sections, each with a short heading (these become YouTube chapters). Build the idea step by step:
   what's happening, why it matters, what most people get wrong, what to do instead. Use small stories and
   everyday examples ("Imagine a guy named..."), contrast old thinking vs new thinking.
3. Once around the middle, ask viewers a direct question to answer in the comments.
4. End: a powerful reflective close that ties back to the hook, then one natural line inviting them to subscribe
   ("if this made you think, join the inner circle").
{vorall_rule}

{plain_rule}

RULES
- Speak to "you". Short sentences. Rhythm. Some one-line punches. American English.
- Be honest and grounded: no invented statistics, studies, quotes or names of real people's claims. If you use a number,
  it must be widely known and safe; otherwise say "many", "most", "a growing number".
- No financial or investment advice (no "buy this", no promised returns), no get-rich-quick hype, no fearmongering.
  Talk about AGI/ASI/UBI as possibilities and debates, not certainties.
- Original writing only. Never reuse another creator's title, phrasing or structure.
- Each scene: 1-3 sentences of narration (8-40 words).
- caption: a short line the viewer READS (3-12 words), usually the key sentence of that scene, word for word or tightened.
- underline: 1-3 consecutive words copied exactly from the caption (the key words), or "" for none.
- kind: the drawing for the scene, from this list ONLY (pick what fits the meaning; use at least 14 different kinds;
  don't use the same kind twice in a row):
{kinds}
- params: usually {{}}. For "crossroads" give {{"labels": ["TWO", "WORDS"]}} (max 8 letters each).
  For "calendar" you may give {{"tired": true}}.
- move: true for about 1 in 4 scenes, where motion adds meaning (walking, a chart growing, sand falling, a clock spinning,
  someone walking out of a cage or through a door, the road ahead).
- layout: "split" (drawing left, caption right) for most scenes; "top" (caption above the drawing) for about 1 in 6;
  "center" (big caption only, no drawing; kind = "") for 3-5 punchline moments.

ALSO WRITE
- title: max 65 characters, curiosity + clear benefit, honest (no fake claims), no ALL CAPS words except AI/AGI/UBI/ASI.
- Never use emoji or the characters < and > anywhere (the font can't draw emoji; YouTube rejects < >).
- thumbnail: 2-5 huge words (different from the title, provoking), the word(s) to underline, and the best kind.
- short: a stand-alone 40-55 second vertical Short on the same idea (95-125 words in 5-8 scenes), with its own hook
  in the first sentence, ending with a line that makes people want the full video. Same scene fields (layout ignored).
  Its title: max 70 characters.
- youtube.description: 3 short paragraphs. Line 1 = a hook that repeats the main keyword naturally (it shows in search).
  Then what the viewer will learn, then a question to comment on. No links (they're added separately).
- youtube.hashtags: 3-5 hashtags, the first being the most searched one for this topic.
- youtube.tags: 35-45 search phrases people type on YouTube to find exactly this topic (lowercase, no #).
  Strictly about this video: no random, generic or unrelated words, no other creators' names.
- youtube.hashtags must also be strictly about this video's topic.

- voice: the narrator for THIS video, one of: {voices}. Use the main voice (am_echo) unless another clearly
  suits this video better.

Return JSON:
{{"title": "...", "voice": "am_echo", "sections": [{{"heading": "...", "scenes": [{{"narration": "...", "caption": "...", "underline": "...",
   "kind": "...", "params": {{}}, "move": false, "layout": "split"}}]}}],
  "thumbnail": {{"text": "...", "underline": "...", "kind": "..."}},
  "short": {{"title": "...", "scenes": [{{"narration": "...", "caption": "...", "underline": "...", "kind": "...", "params": {{}}, "move": false}}]}},
  "youtube": {{"description": "...", "hashtags": ["#..."], "tags": ["..."]}},
  "vorall_mention": true/false}}
"""

VORALL_YES = """
VORALL TECHNOLOGIES (do this once, naturally, near the end before the close - never as an ad break):
one or two scenes where the narrator says that if you have an idea for an app, a website or software and don't know
how to build it, Vorall Technologies builds exactly that, and they can find them at voralltech.com. Make it feel like
a helpful tip that follows from the video's message. Caption like "Got an idea? Let's build it." with kind "build_app".
Set vorall_mention to true."""
VORALL_NO = """
Do NOT mention Vorall Technologies or any company or product promotion in the narration. Set vorall_mention to false."""


_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D]")


def txt(v, limit: int | None = None) -> str:
    """Plain, safe text: no emoji (the font can't draw them), no < > (YouTube rejects them), no stray spaces."""
    t = _EMOJI.sub("", str(v or ""))
    t = re.sub(r"</?[A-Za-z][^<>]*>", "", t)              # stray HTML tags: drop them
    t = re.sub(r"\s*>\s*", " over ", t)                  # "Freedom > Money" -> "Freedom over Money"
    t = re.sub(r"\s*<\s*", " under ", t)
    t = re.sub(r"[\x00-\x08\x0b-\x1f]", "", t)
    t = re.sub(r"[ \t]+", " ", t).strip()
    return t[:limit].strip() if limit else t


def hashtag(h) -> str:
    """'#future of work' -> '#futureofwork' (YouTube hashtags can't hold spaces or symbols)."""
    core = re.sub(r"[^0-9A-Za-z]", "", str(h or ""))
    return "#" + core if core and not core.isdigit() else ""


def _params(kind: str, p) -> dict:
    p = p if isinstance(p, dict) else {}
    out = {}
    if kind == "crossroads":
        labels = p.get("labels")
        if isinstance(labels, str):
            labels = re.split(r"[,/|]+", labels)
        labels = [re.sub(r"[^A-Za-z0-9 $%-]", "", str(x)).strip().upper()[:8] for x in (labels or [])]
        labels = [x for x in labels if x][:2]
        out["labels"] = labels if len(labels) == 2 else ["NEW", "OLD"]
    if kind == "calendar":
        out["tired"] = bool(p.get("tired"))
    return out


def _clean_scene(s: dict, prev_kind: str | None, vertical: bool = False) -> dict:
    kind = str(s.get("kind") or "").strip().lower().replace(" ", "_").replace("-", "_")
    layout = str(s.get("layout") or "split").lower()
    if layout not in ("split", "top", "center"):
        layout = "split"
    if layout == "center" and not vertical:
        kind = ""
    elif kind not in SCENES:
        kind = "thinking" if prev_kind != "thinking" else "lightbulb"
    cap = txt(re.sub(r"\s+", " ", voices.real_sites(s.get("caption"))))         # the real address, never "dot com"
    narr = txt(re.sub(r"\s+", " ", voices.real_sites(s.get("narration"))))
    if not cap:
        cap = " ".join(narr.split()[:9])
    if len(cap.split()) > 14:
        cap = " ".join(cap.split()[:14])
    ul = txt(s.get("underline"))
    if ul and ul.lower() not in cap.lower():
        ul = ""
    params = _params(kind, s.get("params"))
    return {"narration": narr, "caption": cap, "underline": ul, "kind": kind, "params": params,
            "move": bool(s.get("move")), "layout": layout}


def normalise(script: dict) -> dict:
    prev = None
    secs = []
    for sec in script.get("sections") or []:
        scenes = []
        for s in sec.get("scenes") or []:
            if not isinstance(s, dict) or not str(s.get("narration") or "").strip():
                continue
            c = _clean_scene(s, prev)
            prev = c["kind"]
            scenes.append(c)
        if scenes:
            secs.append({"heading": txt(sec.get("heading"), 60) or "Part", "scenes": scenes})
    script["sections"] = secs
    sh = script.get("short") or {}
    sscenes, prev = [], None
    for s in sh.get("scenes") or []:
        if isinstance(s, dict) and str(s.get("narration") or "").strip():
            c = _clean_scene(s, prev, vertical=True)
            if not c["kind"]:
                c["kind"] = "lightbulb"
            prev = c["kind"]
            sscenes.append(c)
    script["short"] = {"title": txt(sh.get("title") or script.get("title", ""), 88), "scenes": sscenes}
    th = script.get("thumbnail") or {}
    tk = str(th.get("kind") or "").strip()
    script["thumbnail"] = {"text": txt(th.get("text") or script.get("title", ""), 40),
                           "underline": txt(th.get("underline")),
                           "kind": tk if tk in SCENES else "thinking"}
    yt = script.get("youtube") or {}
    script["youtube"] = {"description": txt(voices.real_sites(yt.get("description")), 3500),
                         "hashtags": [h for h in (hashtag(x) for x in (yt.get("hashtags") or [])) if h][:5],
                         "tags": [t for t in (txt(x, 60).replace(",", " ") for x in (yt.get("tags") or [])) if t][:45]}
    script["voice"] = txt(script.get("voice"), 20)
    script["title"] = txt(voices.real_sites(script.get("title")), 100) or "The Inner Circle Society"
    return script


def scenes_count(script: dict) -> int:
    return sum(len(sec["scenes"]) for sec in script["sections"])


def words(script: dict) -> int:
    return sum(len(s["narration"].split()) for sec in script["sections"] for s in sec["scenes"])


def write(topic: dict, cfg: dict, model: str, vorall_allowed: bool) -> dict:
    minutes = cfg["schedule"]["minutes"]
    wpm = 150
    kinds = "\n".join(f"  - {k}: {v}" for k, v in SCENE_HELP.items())
    ex = "; ".join(f'"{e["title"]}" ({e["views"]:,} views)' for e in topic.get("popular_examples", [])) or "n/a"
    use_vorall = vorall_allowed and bool(topic.get("vorall_fit"))
    prompt = PROMPT.format(voices="; ".join(f"{k} = {v}" for k, v in (cfg.get("voices") or {cfg.get("voice", "am_echo"): "main"}).items()),
                           plain_rule=plain.RULE, channel=cfg["channel"]["name"], topic=topic["topic"], angle=topic.get("angle", ""),
                           pillar=topic.get("pillar", ""), question=topic.get("audience_question", ""), examples=ex,
                           minutes=minutes, words_lo=int(minutes * wpm * 1.0), words_hi=int(minutes * wpm * 1.12),
                           scenes_lo=int(minutes * 6), scenes_hi=int(minutes * 7.5), kinds=kinds,
                           vorall_rule=VORALL_YES if use_vorall else VORALL_NO)
    recent = cfg.get("recent_kinds") or []
    if recent:                                     # OWNER RULE: different drawings from the last videos
        prompt += ("\nDRAWINGS USED IN THE LAST 2 VIDEOS - pick OTHER kinds whenever another one also shows what is "
                   "being said (only reuse one of these when nothing else fits): " + ", ".join(recent))
    best = None
    for attempt in range(3):
        out = ask(prompt, model, temperature=0.95)
        if isinstance(out, list):                  # the 'lite' fallback model sometimes wraps the answer in a list
            out = next((x for x in out if isinstance(x, dict) and x.get("sections")), None)
        if not isinstance(out, dict) or not out.get("sections"):
            continue
        sc = normalise(out)
        n = words(sc)
        print(f"[writer] draft {attempt + 1}: \"{sc['title']}\" - {n} words, "
              f"{sum(len(s['scenes']) for s in sc['sections'])} scenes, short {len(sc['short']['scenes'])} scenes")
        if scenes_count(sc) < 25:                      # too thin to be a real 8-10 minute video
            continue
        if best is None or abs(n - minutes * wpm) < abs(words(best) - minutes * wpm):
            best = sc
        if minutes * wpm * 0.88 <= n <= minutes * wpm * 1.3 and len(sc["short"]["scenes"]) >= 3:
            break
    if not best:
        raise RuntimeError("Gemini did not write a usable script (3 tries)")
    best["vorall_mention"] = bool(best.get("vorall_mention")) and use_vorall
    if not use_vorall:                                   # belt and braces: no stray promotion
        for sec in best["sections"]:
            sec["scenes"] = [s for s in sec["scenes"] if "vorall" not in s["narration"].lower()]
        best["sections"] = [sec for sec in best["sections"] if sec["scenes"]]
    best["topic"] = topic
    best["words"] = words(best)
    return best


def make_plain(script: dict, cfg: dict, model: str) -> None:
    """OWNER RULE (all channels): easy to understand - same quality, simpler words (see engine/plain.py).
    Rewrites only the lines that read too hard, before the voice is recorded. Never raises."""
    ch = cfg["channel"]["name"]
    scenes = [s for sec in script.get("sections", []) for s in sec.get("scenes", [])]
    plain.simplify(scenes, ask, model, ch, label="main video")
    short = script.get("short") if isinstance(script.get("short"), dict) else {}
    if short.get("scenes"):
        plain.simplify(short["scenes"], ask, model, ch, label="Short")
    yt = script.get("youtube") if isinstance(script.get("youtube"), dict) else {}
    if yt.get("description"):
        yt["description"] = plain.simplify_text(yt["description"], ask, model, ch, label="description")
    script["words"] = words(script)
