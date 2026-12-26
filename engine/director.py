"""Gives every picture its moment, and repairs what is wrong or missing, so a small mistake never stops a video (the views are in studio/stage.js)."""
from __future__ import annotations

import re

from . import season
from .show import path

_read = lambda f: open(path("studio", f), encoding="utf-8").read()
_stage, _folk, _band = _read("stage.js"), _read("folk.js"), _read("band.js")
OLD = ("power", "sky", "roof", "door", "sleep", "sign", "car", "tiny")           # pictures of another show
VIEWS = tuple(v for v in dict.fromkeys(re.findall(r"(\w+): \{ (?:from:|mood:)", _stage.split("const VIEW = {")[1].split("export const VIEWS")[0])) if v not in OLD)
THINGS = tuple(re.findall(r"^  (\w+)\(g\) \{", _read("props.js"), re.M)) + ("car",)
DOES = tuple(dict.fromkeys(re.findall(r"(\w+): \((?:t)?\) =>", _folk.split("export const DO = {")[1].split("\n};")[0])))
FACES = tuple(re.findall(r"(\w+): \{ e:", _folk.split("export const FACE = {")[1].split("\n};")[0]))
CAST = tuple(re.findall(r"^  (\w+): \{ (?:\.\.\.teen|skin)", _band, re.M))
PLACES = ("street", "class", "hall", "stage")
FX = ("grow", "shrink", "shake", "pop", "boom", "freeze", "zap", "flip", "read", "party", "dead", "shades")
TIMES = ("day", "sunset", "night", "morning")
FEELS = ("fun", "calm", "night", "sad", "scary", "rush", "hush", "big")
MOVES = ("still", "bounce", "float", "spin", "shake", "dance", "fall", "walk", "chase", "pop")
THING_FACES = ("calm", "happy", "star", "flat", "huge", "dizzy", "evil", "dot", "shut")
NEEDS = ("thing", "huge", "many")
MORE = {"street": "close", "close": "street", "float": "crowd", "up": "close", "crowd": "close", "run": "crowd", "thing": "street", "huge": "crowd", "many": "close", "empty": "crowd", "poster": "close", "band": "fans", "fans": "band"}


def pick(x, allowed, other=""):
    x = re.sub(r"[^\w]", "", str(x or "").strip().lower())
    return x if x in allowed else other


def _who(asked, cast: dict) -> list[str]:
    out = []
    for q in asked if isinstance(asked, list) else [asked] if asked else []:
        name, does, face = (str(q).lower().split(":") + ["", ""])[:3]
        name = re.sub(r"[^a-z0-9]", "", name)
        if name in cast or name in CAST or re.fullmatch(r"x\d+", name):
            out.append(":".join([name, pick(does, DOES, "stand")] + ([pick(face, FACES)] if pick(face, FACES) else [])))
    return out[:4]


def shot(asked: dict, story: dict, line: int) -> dict:
    s: dict = {"on": line, "view": pick(asked.get("view"), VIEWS, "street"), "who": _who(asked.get("who"), story["cast"])}
    if s["view"] == "close" and not s["who"] and asked.get("thing"):        # a face that belongs to a thing
        s["view"] = "thing"
    s["place"] = pick(asked.get("place"), PLACES, "street")
    if s["view"] in ("band", "fans"):
        s["place"] = "stage"
    if not s["who"] and s["view"] not in ("empty", "band", "fans", "huge", "many", "thing", "crowd", "run", "float") and not (s["view"] == "poster" and asked.get("thing")):
        s["who"] = ["jiho:stand"]
    if thing := pick(asked.get("thing"), THINGS, story.get("thing", "") if s["view"] in NEEDS else ""):
        s["thing"] = thing
    elif s["view"] in NEEDS:
        s["view"] = "street"
    for key, allowed in (("fx", FX), ("time", TIMES), ("feel", FEELS), ("tmove", MOVES), ("tface", THING_FACES), ("do", DOES), ("face", FACES)):
        if q := pick(asked.get(key), allowed):
            s[key] = q
    for key in ("size", "tsize", "count", *story["cast"], *CAST):
        if isinstance(asked.get(key), (int, float)) and asked[key] > 0:
            s[key] = min(asked[key], 60)
    if marks := [m for m in re.findall(r"([a-z0-9]+):([^,]+)", str(asked.get("tags") or "").replace(" ", "_")) if m[0] in CAST + ("all", "thing") or re.fullmatch(r"x\d", m[0])]:
        s["tags"] = ",".join(f"{a}:{b[:14]}" for a, b in marks[:4])
        there = {w.split(":")[0] for w in s["who"]}
        if s["view"] == "close" and marks[0][0] not in there | {"all"}:            # the number belongs to somebody: that is the one we see
            if marks[0][0] != "thing":
                s["who"] = [f"{marks[0][0]}:hips:{'smug' if marks[0][0] == 'dojin' else 'calm'}"]
            elif s.get("thing"):
                s["view"], s["who"] = "thing", []
    for key in ("led", "sfx", "say", "grows", "word"):
        if asked.get(key):
            s[key] = str(asked[key])
    return s


ALSO = {"pigeons": "pigeon", "dumpling": "potato", "rice": "auntie", "cart": "auntie", "grandma": "auntie", "teacher": "principal", "headmaster": "principal", "song": "boombox", "music": "boombox", "drums": "crate", "shoes": "shoe", "chicken": "chicken",
        "snack": "vending", "lunch": "burger", "exam": "homework", "test": "homework", "bus": "bus", "hamster": "hamster", "microphone": "mic", "phone": "phone", "video": "phone", "statue": "statue", "cat": "cat", "cats": "cat", "coolest": "dojin", "locker": "locker"}


def star(story: dict) -> tuple[str, str]:
    """The crazy one of this story: ("thing", its name) or ("who", his name). First what the title is about, then what is seen most."""
    shots = [q for l in story.get("lines") or [] for q in l.get("shots") or [] if isinstance(q, dict)]
    things, people = [t for t in THINGS if t not in season.ONLY_CHRISTMAS and t not in ("bed", "button", "car")], [c for c in CAST if c != "jiho"]
    for text, more in ((story.get("title", ""), ALSO), (story.get("idea", ""), {})):
        for w in re.findall(r"[a-z]+", text.lower()):
            for x in (more.get(w), w, w.removesuffix("s"), w.removesuffix("es")):
                if x in things:
                    return "thing", x
                if x in people and more:
                    return "who", x
    seen: dict = {}
    for q in shots:
        if q.get("thing") in things:
            seen["thing", q["thing"]] = seen.get(("thing", q["thing"]), 0) + (3 if q.get("view") == "huge" else 2 if q.get("tface") else 1)
        for w in q.get("who") or []:
            if (n := str(w).split(":")[0]) in ("dojin", "principal", "auntie"):
                seen["who", n] = seen.get(("who", n), 0) + 1
    return max(seen, key=seen.get) if seen else ("who", "dojin")


def cover(story: dict) -> dict:
    """OWNER RULE: Jiho in front, the crazy one of this story very big behind him, with its number. No sentences. Never the same picture twice in a row."""
    n = int(story.get("n") or 0)
    asked = shot({**(story.get("thumb") or {}), "view": "poster"}, {"cast": {}}, 0) if (story.get("thumb") or {}).get("who") else {}
    base = {"on": 0, "view": "poster", "place": "street", "lay": 0, "time": ("day", "night")[n // 2 % 2]}
    if len(asked.get("who") or []) == 2 and asked["who"][0].startswith("jiho"):
        return base | {"who": asked["who"]} | ({"tags": asked["tags"]} if asked.get("tags") else {})
    kind, name = star(story)
    jiho = ("jiho:hands:shock", "jiho:ear:scream", "jiho:hands:scream", "jiho:shrug:scared")[n % 4]
    number = next((m[1] for l in story.get("lines") or [] for q in l.get("shots") or [] if isinstance(q, dict) for m in [re.search(rf"(?:^|,){'thing' if kind == 'thing' else name}:([^,>]+)", str(q.get("tags") or ""))] if m), ("1%", "1000%", "0%", "2%", "999%")[n % 5])
    if kind == "thing":
        return base | {"who": [jiho], "thing": name, "tface": ("evil", "star", "huge")[n % 3], "tags": f"thing:{number}"}
    return base | {"who": [jiho, f"{name}:{('hips:smug', 'cheer:star', 'hands:power')[n % 3]}"], "tags": f"{name}:{number}"}


def build(story: dict, lines: list[dict]) -> dict:
    """The film: one picture after another. lines = the recorded voice with its times."""
    story = story | {"cast": story.get("cast") or {}}
    shots: list[dict] = []
    time, place = story.get("time", "day"), pick(story.get("place"), PLACES, "street")
    for i, l in enumerate(lines):
        asked = [a for a in story["lines"][i].get("shots") or [] if isinstance(a, dict)] or [{}]
        end = lines[i + 1]["start"] if i + 1 < len(lines) else l["end"] + 2.6
        length = end - l["start"]
        for a in asked:                                            # the place stays until it changes
            place = a["place"] = pick(a.get("place"), PLACES, place)
        some = [shot(a, story, i) for a in asked[:max(1, int(length / .8))]]
        if len(some) == 1 and length > 3.9 and not some[0].get("fx") and i + 1 < len(lines):
            some.append({**{k: v for k, v in some[0].items() if k in ("who", "thing", "time", "place", "tface")}, "view": MORE[some[0]["view"]], "on": i})
        at, words = l["start"], [(re.sub(r"[^a-z0-9']", "", w.lower()), t) for w, t in l["words"]]
        for k, s in enumerate(some):
            word = re.sub(r"[^a-z0-9']", "", s.pop("word", "").lower())
            if k:
                left = len(some) - k
                even = at + (end - at) / (left + 1)
                when = next((t - .06 for w, t in words if w == word and t > at + .5), even)
                at = min(max(when, at + .55), end - .5 * left)
                s["at"] = round(at - l["start"], 3)
            time = s.setdefault("time", time)
            shots.append(s)
    return {"cast": story["cast"], "seed": story.get("n", 1), "shots": shots}
