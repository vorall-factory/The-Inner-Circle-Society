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


def clean(text: str) -> str:
    """Text as it should be spoken: no emoji, URLs said the way people say them."""
    t = re.sub(r"(https?://)?(www\.)?(?=voralltech)", "", text)
    t = re.sub(r"https?://(www\.)?", "", t)
    t = re.sub(r"voralltech\.com/?", "vorall tech dot com", t).replace("Voralltech", "Vorall Tech")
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
