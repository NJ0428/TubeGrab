"""
Notification sound player for TubeGrab.

Plays a short chime on download completion.  Uses only Windows built-in
APIs (winsound / MCI) so no extra dependencies are required.
"""
from __future__ import annotations

import ctypes
import io
import math
import struct
import sys
import threading
import wave
from pathlib import Path

from app.utils.logger import get_logger

logger = get_logger("utils.sound_player")

_SOUNDS_DIR = Path(__file__).resolve().parents[2] / "assets" / "sounds"
DEFAULT_SOUND_PATH = _SOUNDS_DIR / "complete.wav"


# ---------------------------------------------------------------------------
# Default sound generation (no binary assets required)
# ---------------------------------------------------------------------------

def _generate_chime_wav() -> bytes:
    """Generate a short 2-tone ascending chime as 16-bit mono WAV bytes.

    The result is a pleasant 'ding-ding' (~0.5 s total) produced entirely
    from math — no external sound files needed.
    """
    sample_rate = 22050
    # (frequency_hz, duration_s, silence_before_s)
    tones = [
        (880,  0.18, 0.00),
        (1108, 0.28, 0.04),
    ]
    all_samples: list[int] = []
    for freq, duration, pause in tones:
        all_samples.extend([0] * int(sample_rate * pause))
        n = int(sample_rate * duration)
        fade_in = max(1, int(n * 0.08))
        for i in range(n):
            t = i / sample_rate
            if i < fade_in:
                envelope = i / fade_in
            else:
                envelope = math.exp(-3.5 * (i - fade_in) / n)
            val = int(32767 * envelope * math.sin(2 * math.pi * freq * t))
            all_samples.append(max(-32768, min(32767, val)))

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack(f"<{len(all_samples)}h", *all_samples))
    return buf.getvalue()


def ensure_default_sound() -> Path:
    """Ensure the bundled WAV exists on disk; generate it if missing."""
    if not DEFAULT_SOUND_PATH.exists():
        try:
            _SOUNDS_DIR.mkdir(parents=True, exist_ok=True)
            DEFAULT_SOUND_PATH.write_bytes(_generate_chime_wav())
            logger.debug("Default notification sound written: %s", DEFAULT_SOUND_PATH)
        except OSError as exc:
            logger.warning("Could not create default sound: %s", exc)
    return DEFAULT_SOUND_PATH


# ---------------------------------------------------------------------------
# Playback
# ---------------------------------------------------------------------------

def _play_blocking(path: Path) -> None:
    """Play *path* synchronously (called from a background thread)."""
    if not path.exists():
        logger.warning("Sound file not found: %s", path)
        return

    suffix = path.suffix.lower()

    if sys.platform == "win32":
        if suffix == ".wav":
            try:
                import winsound  # noqa: PLC0415
                winsound.PlaySound(
                    str(path),
                    winsound.SND_FILENAME | winsound.SND_NODEFAULT,
                )
                return
            except Exception as exc:
                logger.debug("winsound failed (%s); trying MCI", exc)

        # MCI (Windows Media Control Interface) handles WAV, MP3, WMA, etc.
        try:
            mci = ctypes.windll.winmm.mciSendStringW
            alias = "tubegrab_snd"
            # Close any leftover session first
            mci(f"close {alias}", None, 0, None)
            ret = mci(f'open "{path}" alias {alias}', None, 0, None)
            if ret == 0:
                mci(f"play {alias} wait", None, 0, None)
                mci(f"close {alias}", None, 0, None)
            else:
                logger.warning("MCI open failed (code %d) for: %s", ret, path)
        except Exception as exc:
            logger.warning("MCI playback failed: %s", exc)
    else:
        logger.debug("Sound playback not implemented on this platform")


def play_sound(file_path: str = "") -> None:
    """Play the notification sound in a background daemon thread.

    Args:
        file_path: Absolute path to a ``.wav`` or ``.mp3`` file.
                   Pass an empty string (or omit) to use the bundled chime.
    """
    path = Path(file_path) if file_path else ensure_default_sound()
    thread = threading.Thread(
        target=_play_blocking,
        args=(path,),
        daemon=True,
        name="sound-player",
    )
    thread.start()
