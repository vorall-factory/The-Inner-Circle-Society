"""The whole bot, with pretend Drive, YouTube, GitHub and Gemini: it plans, never posts twice and survives failures."""
import datetime as dt
import json

import pytest

import re

from engine import bot, director, season, stories, writer
from engine.show import CONFIG, out

REAL = writer.write
FILES, STARTED, POSTED, MAIL = {}, [], [], []


class Drive:
    def ensure_folder(self, name, parent): return name
    def list_files(self, f): return [{"name": n, "id": n} for n in FILES]
    def download(self, i, p): open(p, "w").close()
    def read_json(self, f, n, d): return json.loads(FILES[n]) if n in FILES else d
    def write_json(self, f, n, o): FILES[n] = json.dumps(o)
    def upload_file(self, f, p, n, m): FILES[n] = '"file"'
    def delete(self, i): FILES.pop(i)


class YouTube:
    full = False
    def __init__(self, env): pass
    def video_at(self, when, minutes=5): return next((v for v in POSTED if v["at"] == when), None)
    def upload(self, file, meta, when, **k):
        if YouTube.full:
            raise bot.google_io.NoRoom("full")
        POSTED.append({"id": f"v{len(POSTED)}", "title": meta["title"], "at": dt.datetime.fromisoformat(when.replace("Z", "+00:00"))})
        return POSTED[-1]["id"]
    def thumbnail(self, v, f): return True
    def move(self, vid, when): pass


@pytest.fixture(autouse=True)
def pretend(monkeypatch):
    for x in (FILES, STARTED, POSTED, MAIL):
        x.clear()
    YouTube.full = False
    monkeypatch.setitem(CONFIG, "posting", CONFIG["posting"] | {"active": True, "from": dt.date(2026, 12, 25)})
    monkeypatch.setattr(bot, "now", lambda: dt.datetime(2026, 12, 24, 20, 0, tzinfo=bot.NY))
    monkeypatch.setattr(bot.google_io, "Drive", Drive)
    monkeypatch.setattr(bot.google_io, "YouTube", YouTube)
    monkeypatch.setattr(bot.google_io, "send_email", lambda *a: MAIL.append(a))
    monkeypatch.setattr(bot, "working", lambda: [])
    monkeypatch.setattr(bot, "github", lambda m, w, b=None: STARTED.append((b["inputs"]["day"], int(b["inputs"]["place"]))) or {})
    monkeypatch.setattr(bot.review, "problems", lambda *a: [])
    calls = []
    monkeypatch.setattr(writer, "write", lambda seconds, done, seed, now: calls.append((seed, seconds)) or {"title": f"Its Own {seed} 😱", "idea": "x", "lines": [], "seconds": seconds})
    return calls


def finished(day, place):
    bot.fetch(day, place)
    json.dump([{"end": 92.0}], open(out(f"{day}_{place}_lines.json"), "w"))
    return bot.finish(day, place)


def test_a_day_is_written_one_story_each(pretend):
    bot.plan()
    assert STARTED == [("261225", p) for p in (1, 2, 3)], "3 at a time"
    told = json.loads(FILES["told.json"])
    assert len({t["title"] for t in told}) == 5 and 1 in [t["story"] for t in told]
    for t in told:                                          # a story that is already written goes where its length fits
        one = json.loads(FILES[f"story_261225_{t['place']:02d}.json"])
        assert one["seconds"] == bot.short_lengths(dt.date(2026, 12, 25))[t["place"] - 1]
    before = len(pretend)
    bot.plan()
    assert len(pretend) == before, "nothing is written twice"


def test_nothing_happens_while_posting_is_off(monkeypatch):
    monkeypatch.setitem(CONFIG, "posting", CONFIG["posting"] | {"active": False})
    bot.plan()
    assert not STARTED and not FILES


def test_posts_once_and_on_time():
    bot.plan()
    finished("261225", 3)
    finished("261225", 3)
    assert len(POSTED) == 1 and POSTED[0]["at"].astimezone(bot.NY) == dt.datetime(2026, 12, 25, 16, 0, tzinfo=bot.NY)
    assert POSTED[0]["title"] == json.loads(FILES["story_261225_03.json"])["title"]


def test_youtube_is_full_and_the_video_waits():
    bot.plan()
    YouTube.full = True
    finished("261225", 3)
    assert "waiting_261225_03.mp4" in FILES and "done_261225_03.json" not in FILES
    YouTube.full = False
    FILES.pop("full.json")
    bot.plan()
    assert "done_261225_03.json" in FILES and len(POSTED) == 1


def test_gemini_is_out_of_room(monkeypatch):
    def no(*a, **k): raise RuntimeError("Gemini did not answer")
    monkeypatch.setattr(writer, "write", no)
    monkeypatch.setattr(stories, "next_one", lambda used, seconds, season="": 0)
    assert bot.plan() == 0 and not STARTED, "it stops quietly and the next run tries again"


def test_owner_hears_when_it_is_late(monkeypatch):
    monkeypatch.setattr(bot, "now", lambda: dt.datetime(2026, 12, 25, 14, 0, tzinfo=bot.NY))
    bot.watch()
    bot.watch()
    assert len(MAIL) == 1


def test_every_written_story_fits_the_studio():
    flat = lambda x: re.sub(r"[^a-z0-9']", "", x.lower())
    for s in stories.STORIES:
        assert s["seconds"] in (95, 170) and s["title"] and s["idea"] and s["thumb"], s["file"]
        assert s["lines"][0]["say"].startswith("In this town,") and any(n in " ".join(l["say"] for l in s["lines"]).lower() for n in ("jiho", "yuna", "bin")), s["file"]
        for l in s["lines"]:
            assert 1 <= len(l["shots"]) <= 5
            for q in l["shots"]:
                assert q["view"] in director.VIEWS and q.get("thing", "duck") in director.THINGS, (s["file"], q)
                for w in q.get("who", []):
                    name, does, face = (w.split(":") + ["stand", "calm"][len(w.split(":")) - 1:])[:3]
                    assert (name in director.CAST or name in s["cast"] or name[0] == "x") and does in director.DOES and face in director.FACES, (s["file"], w)
                for key, allowed in (("fx", director.FX), ("time", director.TIMES), ("feel", director.FEELS), ("tmove", director.MOVES), ("tface", director.THING_FACES), ("place", director.PLACES)):
                    assert key not in q or q[key] in allowed, (s["file"], key, q[key])
                assert "word" not in q or flat(q["word"]) in [flat(w) for w in l["say"].split()], (s["file"], q["word"])


def test_bad_pictures_are_repaired():
    """Whatever Gemini writes, every picture is one the studio can draw."""
    said = [{"say": f"Line {i} is said here now.", "shots": q} for i, q in enumerate([
        [{"view": "street", "who": ["nobody:fly"]}], [{"view": "dragon"}, {"view": "huge"}], [], [{"view": "up", "who": ["mina:point"]}], "x", [{"view": "thing", "thing": "spaceship", "who": "principal:hold", "time": "night"}], [{"view": "close"}]])]
    lines = [{"start": i * 4.0, "end": i * 4 + 3.0, "words": [["Line", i * 4.0], ["here", i * 4 + 2.0]]} for i in range(len(said))]
    film = director.build({"title": "x", "cast": {}, "lines": said}, lines)
    for a, b in zip(film["shots"], film["shots"][1:]):
        assert a["on"] * 4 + a.get("at", 0) < b["on"] * 4 + b.get("at", 0)
    for s in film["shots"]:
        assert s["view"] in director.VIEWS and all(w.split(":")[0] in director.CAST and w.split(":")[1] in director.DOES for w in s["who"])
        assert s["view"] not in director.NEEDS or s["thing"] in director.THINGS
    assert film["shots"][-1]["time"] == "night"


def test_the_words_are_checked():
    good = ["In this town, nobody whispers."] + [f"{('Jiho', 'Mina', 'Taeo')[i % 3]} {chr(97 + i % 26) * 6} {chr(98 + i % 24) * 5} {chr(122 - i % 26) * 7} number {i}." for i in range(40)]
    assert not writer.problems(good, writer.count(good))
    assert writer.problems(["Once upon a time."], 300) and writer.problems(good + ["The gun is here."], 240)
    assert writer.title('"The Big. Quiet" thing') == "The Big Quiet thing 🎤"


def test_its_own_story_from_start_to_end(monkeypatch):
    said = ["In this town, nobody whispers."] + [f"{('Jiho', 'Mina', 'Taeo')[i % 3]} {chr(97 + i % 26) * 6} {chr(98 + i % 24) * 5} {chr(122 - i % 26) * 7} number {i}." for i in range(48)]
    monkeypatch.setattr(writer.gemini, "ask", lambda prompt, *a, **k: {"shots": ["street mina:talk ; close jiho:cry:sob word=house"] * 49, "thumb": "mina:up:scream"} if "THE STUDIO CAN SHOW" in prompt else {"title": "A Rule 🎄", "idea": "x", "lines": said})
    monkeypatch.setattr(writer.gemini, "last_was_lite", lambda: False)
    one = REAL(95, [], 5, season.of(dt.date(2026, 12, 25)))
    assert one["title"] == "A Rule 🎄" and one["thumb"]["who"] == ["mina:up:scream"] and one["lines"][3]["shots"][1]["word"] == "house"


def test_drive_stays_small_and_nothing_is_forgotten():
    FILES["thumb_261201_01.jpg"] = FILES["thumb_261225_01.jpg"] = FILES["waiting_261224_05.mp4"] = '"file"'
    FILES["story_261224_05.json"] = json.dumps({"title": "Late One 😱", "idea": "x", "made": "waiting_261224_05.mp4", "waiting": True, "lasts": 95, "fixed": True})
    bot.tidy(bot.Memory())
    assert "thumb_261201_01.jpg" not in FILES and "thumb_261225_01.jpg" in FILES
    assert [p["title"] for p in POSTED] == ["Late One 😱"] and "waiting_261224_05.mp4" not in FILES and "done_261224_05.json" in FILES
    bot.tidy(bot.Memory())
    assert len(POSTED) == 1


def test_a_long_story_gets_its_full_length(monkeypatch):
    """The light writer always stops too early (or never stops): the words still fit the video."""
    for each in (4, 40):
        n = [0]
        def ask(prompt, *a, **k):
            if '"steps"' in prompt:
                return {"title": "x", "idea": "x", "steps": [f"step {i}" for i in range(16)]}
            n[0] += 1
            return {"lines": [f"Call {n[0]} says line {i} and some more little words here." for i in range(each)]}
        monkeypatch.setattr(writer, "_ask", ask)
        monkeypatch.setattr(writer, "examples", lambda *a: "")
        words = writer.count(writer.in_steps(170, [], 1, 540, {"name": "x", "about": "y"})["lines"])
        assert (400 if each == 4 else 460) < words < 640, (each, words)


def test_a_title_never_stops_in_the_middle():
    assert writer.title("Jiho Made the Countdown Stop at Midnight ⏰") == "Jiho Made the Countdown Stop at Midnight ⏰"
    assert writer.title("Jiho Made the Whole Countdown Stop at Midnight ⏰") == "Jiho Made the Whole Countdown Stop ⏰"
    assert writer.title("What Is It For ⏰") == "What Is It ⏰" and writer.title("The Gravity Is Off ⏰") == "The Gravity Is Off ⏰"


def test_the_town_is_always_the_same_and_no_holidays():
    a, b = season.of(dt.date(2026, 12, 25)), season.of(dt.date(2027, 7, 4))
    assert a == b and a["look"] == "spring"
    assert season.fresh(a, 1)["about"] != season.fresh(a, 2)["about"]
    assert any("not that holiday" in x or "christmas" in x for x in writer.problems(["In this town, it is Christmas. Jiho."], 6, a))


def test_the_thumbnail_is_about_its_story():
    """OWNER RULE: Jiho and the crazy one of this story, with its number."""
    a = lambda title, **k: director.cover({"title": title, "n": 1000, "lines": [], **k})
    assert a("The Pigeon Joined the Band 🐦")["thing"] == "pigeon" and a("Dojin Hired a Crowd 😎")["who"][1].startswith("dojin")
    assert len({json.dumps(a("Dojin", n=1000 + i)) for i in range(8)}) >= 5
    for s in stories.STORIES:
        c = director.cover(s)
        assert c["who"][0].startswith("jiho") and c["tags"]


def test_what_jiho_sees_is_checked():
    s = lambda t: director.shot({"view": "crowd", "tags": t}, {"cast": {}}, 0).get("tags")
    assert s("dojin:2%,x1:40%") == "dojin:2%,x1:40%" and s("taeo:♥ CHICKEN") == "taeo:♥_CHICKEN" and s("nobody:2%") is None and s("all:100%") == "all:100%"
    q = director.shot({"view": "close", "who": ["jiho:ear"], "tags": "dojin:0%"}, {"cast": {}}, 0)
    assert q["who"][0].startswith("dojin")
    q = director.shot({"view": "close", "who": ["jiho:ear"], "tags": "thing:99%", "thing": "shoe"}, {"cast": {}}, 0)
    assert q["view"] == "thing" and q["thing"] == "shoe"


def test_the_stories_are_different():
    """OWNER RULE: the stories have to be different, so it won't get boring."""
    a = [season.mix(i) for i in range(400)]
    for x, y in zip(a, a[1:]):
        assert x["kind"] != y["kind"] and x["star"] != y["star"] and x["where"] != y["where"]
    assert len({json.dumps(x) for x in a[:200]}) == 200
    assert "Taeo" in season.fresh(season.of(dt.date(2027, 1, 1)), 0)["about"] or season.mix(0)["star"] != "Taeo"


def test_the_band_is_the_foundation_of_every_story():
    """OWNER RULE: whatever happens, it is always K-Blox."""
    alone = ["In this town, Dojin buys a hat."] + [f"The principal counts to number {i}." for i in range(40)]
    assert any("K-Blox" in b for b in writer.problems(alone, writer.count(alone)))
    for s in stories.STORIES:
        said = " ".join(l["say"] for l in s["lines"]).lower()
        assert sum(n in said for n in ("jiho", "mina", "taeo", "bin", "yuna")) >= 3, s["title"]


def test_pictures_do_not_get_boring():
    """OWNER RULE: never the same picture twice in a row."""
    said = [{"say": f"Line {i} is said here now.", "shots": [{"view": "thing", "thing": "shoe"}] if i % 3 else [{"view": "close", "who": ["principal:stand"]}, {"view": "close", "who": ["principal:stand"]}]} for i in range(24)]
    lines = [{"start": i * 4.0, "end": i * 4 + 3.0, "words": [["Line", i * 4.0], ["here", i * 4 + 2.0]]} for i in range(24)]
    film = director.build({"title": "x", "n": 1003, "cast": {}, "lines": said}, lines)["shots"]
    key = lambda q: (q["view"], [w.split(":")[0] for w in q["who"]], q.get("thing"))
    assert all(key(a) != key(b) for a, b in zip(film, film[1:]))
    assert all(q["view"] in director.VIEWS for q in film) and len({q["view"] for q in film}) >= 5
    assert sum(any(w.split(":")[0] in director.GANG for w in q["who"]) for q in film) > len(film) * 0.6


def test_no_sentence_twice():
    a = ["In this town, x.", "And the red snack cart floats right past the window.", "The red snack cart floats right past the window.", "The red snack cart floats right past the second-floor window.", "Two.", "Two."]
    assert writer.fresh_lines(a) == [a[0], a[1], "Two.", "Two."]
    assert director.shot({"view": "thing", "thing": "octopus"}, {"cast": {}}, 0)["thing"] == "squid"
