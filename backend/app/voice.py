"""TTS for Amy — Piper (offline) + macOS afplay.
Speaks after the full response is assembled. Silently degrades to
text-only if the voice model or piper is missing.
"""
import os
import re
import sys
import shutil
import tempfile
import subprocess
import threading
import time

_DEFAULT_VOICE = os.path.expanduser(
    "~/ava-companion/voices/en_US-amy-medium.onnx"
)
VOICE = os.environ.get("AMY_VOICE", _DEFAULT_VOICE)
LENGTH_SCALE = os.environ.get("AMY_SPEED", "0.85")

_PRONUNCIATION = []


def _phonetic(text: str) -> str:
    for pat, repl in _PRONUNCIATION:
        text = pat.sub(repl, text)
    return text


def _player():
    if shutil.which("afplay"):
        return ["afplay"]
    if shutil.which("ffplay"):
        return ["ffplay", "-autoexit", "-nodisp", "-loglevel", "quiet"]
    return None


def _speak_blocking(text: str):
    if not text.strip():
        return
    if not os.path.exists(VOICE):
        return
    wav = None
    try:
        wav = tempfile.NamedTemporaryFile(suffix=".wav", delete=False).name
        subprocess.run(
            [sys.executable, "-m", "piper", "-m", VOICE,
             "--length-scale", LENGTH_SCALE, "-f", wav],
            input=_phonetic(text).encode(),
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        player = _player()
        if player:
            r = subprocess.run(player + [wav], check=False,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if r.returncode != 0:
                time.sleep(0.3)
                subprocess.run(player + [wav], check=False,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as exc:
        pass  # never crash the server on TTS failure
    finally:
        if wav and os.path.exists(wav):
            os.remove(wav)


def speak_async(text: str):
    """Fire-and-forget TTS — returns immediately, speaks in background."""
    t = threading.Thread(target=_speak_blocking, args=(text,), daemon=True)
    t.start()
