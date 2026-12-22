"""Narration with Kokoro (free, runs on the CPU). The narrator is Kokoro's "am_fenrir" voice.

speak(text) -> audio float32 @ 24 kHz
Without Kokoro installed (local previews) it returns silence of the right length, so the rest still runs.
"""
from __future__ import annotations

import re

import numpy as np

SR = 24000
_PIPE = None
_OK = None


def available() -> bool:
    global _OK
    if _OK is None:
        try:
            import kokoro  # noqa: F401
            _OK = True
        except Exception:
            _OK = False
    return _OK


def _pipe():
    global _PIPE
    if _PIPE is None:
        from kokoro import KPipeline
        _PIPE = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")
    return _PIPE


# ---------------------------------------------------------------- OWNER RULE: websites are said "dot com"
# The voice can't read "." - so for the VOICE every website is rewritten with the word "dot"
# ("bookinggecko.com" -> "booking gecko dot com"), while captions / bubbles / descriptions keep the
# real ".com". Applies to every website, on every channel, now and in the future.
_SPOKEN_NAMES = {"bookinggecko": "booking gecko", "voralltech": "vorall tech",
                 "disciplinefrequencyzone": "discipline frequency zone", "eclatnyc": "eclat N Y C",
                 "jimmygeffrard": "jimmy geffrard"}
_TLDS = "com|net|org|io|co|tv|app|ai|us|me|info|biz|dev|shop|store|online|site|nyc|ht"
DOMAIN_RE = re.compile(r"(?:https?://)?(?:www\.)?((?:[a-z0-9-]+\.)+(?:" + _TLDS + r"))\b(/[\w\-/?=&%#]*)?", re.I)


# Scripts sometimes write a website the way it is said ("vorall tech dot com"). real_sites() turns that back into the real
# address ("voralltech.com") BEFORE anything is spoken or shown, so captions, bubbles and titles always show the real one.
# "The dot com bubble" and the like are left alone.
_NOT_SITE = {"the", "a", "an", "this", "that", "these", "those", "of", "and", "or", "in", "on", "at", "to", "with", "by", "from",
             "during", "after", "before", "first", "big", "early", "late", "every", "about", "new", "old", "its", "his", "her",
             "their", "your", "our", "my", "is", "was", "like", "as", "than", "any", "some", "no", "for", "into", "called"}
_ERA = r"(?!\s*(?:bubble|boom|crash|bust|burst|era|age|craze|mania|company|companies|compan|startups?|stocks?|days|world|years|millionaires?|billionaires?|collapse|gold rush|business(?:es)?|wave|frenzy|fever))"
_DOT = r"\s*(?:\bdot\b|\.)\s*"
_NAME_RES = [(re.compile(r"\b" + r"\s*".join(re.escape(c) for c in k) + _DOT + r"com\b", re.I), k + ".com") for k in _SPOKEN_NAMES]
_SAID_RE = re.compile(r"\b((?:[a-z0-9-]+\s+dot\s+)+)(com|net|org|io|co|tv|app|ai|dev|shop|store|online)\b" + _ERA, re.I)


def real_sites(text: str) -> str:
    """'visit vorall tech dot com' -> 'visit voralltech.com' (upper case stays upper case)."""
    text = str(text or "")
    keep = lambda m, s: s.upper() if m.group(0).isupper() else s
    for rx, site in _NAME_RES:
        text = rx.sub(lambda m: keep(m, site), text)

    def said(m):
        names = re.split(r"\s+dot\s+", m.group(1).strip() + " ", flags=re.I)
        names = [n.strip() for n in names if n.strip()]
        names[-1] = re.sub(r"\s+dot$", "", names[-1], flags=re.I)
        if names[0].lower() in _NOT_SITE or names[0].isdigit():
            return m.group(0)
        return keep(m, ".".join(names + [m.group(2)]).lower())
    text = _SAID_RE.sub(said, text)
    return re.sub(r"\b(www|app)\s+dot\s+(?=[a-z0-9-]+\.)", r"\1.", text, flags=re.I)


def say_domain(domain: str) -> str:
    return " dot ".join(_SPOKEN_NAMES.get(p.lower(), p.lower()) for p in domain.split("."))


def speakable(text: str) -> str:
    """Text as the voice should read it: every website spoken with the word 'dot'."""
    return DOMAIN_RE.sub(lambda m: say_domain(m.group(1)), text or "")


def caption_words(words: list, text: str) -> list:
    """Word timings come back as spoken ('booking', 'gecko', 'dot', 'com'); captions must show the real
    'bookinggecko.com' - merge those spoken words back into the website, keeping the timing."""
    norm = lambda w: re.sub(r"[^\w]", "", str(w).lower())
    for m in DOMAIN_RE.finditer(text or ""):
        phrase = [norm(w) for w in say_domain(m.group(1)).split()]
        shown = m.group(0)
        k = len(phrase)
        for i in range(len(words) - k + 1):
            if [norm(w[0]) for w in words[i:i + k]] == phrase:
                words = words[:i] + [(shown, words[i][1], words[i + k - 1][2])] + words[i + k:]
                break
    return words


def clean(text: str) -> str:
    """Text as it should be spoken: no emoji, URLs said the way people say them."""
    t = speakable(real_sites(text))                                  # OWNER RULE: every website spoken "dot com"
    t = t.replace("Voralltech", "Vorall Tech")
    t = t.replace("AGI", "A.G.I.").replace("ASI", "A.S.I.").replace("UBI", "U.B.I.")
    t = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", "", t)
    return re.sub(r"\s+", " ", t).strip()


def speak(text: str, voice: str = "am_fenrir", speed: float = 1.0) -> np.ndarray:
    text = clean(text)
    if not available():
        n = int(SR * (len(text.split()) * 60 / 160 / speed + 0.2))
        return np.zeros(n, np.float32)
    chunks = []
    for r in _pipe()(text, voice=voice, speed=speed, split_pattern=r"\n+"):
        if r.audio is None:
            continue
        chunks.append(r.audio.numpy() if hasattr(r.audio, "numpy") else np.asarray(r.audio))
    if not chunks:
        return np.zeros(SR // 2, np.float32)
    a = np.concatenate(chunks).astype(np.float32)
    # trim leading/trailing silence so scenes flow
    nz = np.where(np.abs(a) > 0.01)[0]
    if len(nz):
        a = a[max(0, nz[0] - 600): nz[-1] + 2400]
    return a
