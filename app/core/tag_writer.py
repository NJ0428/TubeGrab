"""
TagWriter — write ID3 / MP4 metadata tags to downloaded audio files.

Supports:
  MP3  → ID3v2 tags via mutagen.id3
  M4A  → iTunes MP4 atoms via mutagen.mp4

Tag fields written:
  - Title       (song title = video title)
  - Artist      (channel name)
  - Album       (video title — treats each video as its own album)
  - Year        (upload year, if available)
  - Genre       (always "YouTube")
  - Album Art   (thumbnail downloaded from thumbnail_url)

Requires:  mutagen >= 1.47.0   (pip install mutagen)
           httpx               (already a project dependency)
"""

from __future__ import annotations

from pathlib import Path

from app.models.download_task import DownloadTask
from app.utils.logger import get_logger

logger = get_logger("core.tag_writer")


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def write_tags(filepath: str, task: DownloadTask) -> None:
    """Write metadata tags to *filepath* using info from *task*.

    Silently skips non-audio files or when mutagen is unavailable.

    Args:
        filepath: Absolute path to the downloaded audio file.
        task:     The DownloadTask that produced the file.
    """
    ext = Path(filepath).suffix.lower()
    if ext not in (".mp3", ".m4a"):
        logger.debug("Skipping tag writing — not an audio file: %s", filepath)
        return

    try:
        import mutagen  # noqa: F401 — availability check
    except ImportError:
        logger.warning("mutagen is not installed — skipping tag writing. Run: pip install mutagen")
        return

    video = task.video_info
    title  = video.title or ""
    artist = video.channel or ""
    year   = _extract_year(video.upload_date)
    genre  = "YouTube"

    logger.debug("Fetching thumbnail for tags: %s", video.thumbnail_url)
    thumb_data = _fetch_thumbnail(video.thumbnail_url or "")

    try:
        if ext == ".mp3":
            _write_mp3(filepath, title, artist, year, genre, thumb_data)
        else:
            _write_m4a(filepath, title, artist, year, genre, thumb_data)
        logger.info("ID3/MP4 tags written successfully: %s", filepath)
    except Exception as exc:
        logger.error("Failed to write tags for %s: %s", filepath, exc)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _extract_year(upload_date: str) -> str:
    """Return 4-digit year from an upload_date string like '20230415', or ''."""
    if upload_date and len(upload_date) >= 4:
        return upload_date[:4]
    return ""


def _fetch_thumbnail(url: str) -> bytes | None:
    """Download thumbnail image bytes.  Returns None on any failure."""
    if not url:
        return None
    try:
        import httpx
        resp = httpx.get(url, follow_redirects=True, timeout=15)
        if resp.status_code == 200:
            return resp.content
        logger.warning("Thumbnail fetch returned HTTP %d", resp.status_code)
    except Exception as exc:
        logger.warning("Failed to fetch thumbnail for tags: %s", exc)
    return None


# ---------------------------------------------------------------------------
# MP3  (ID3v2.3 / ID3v2.4)
# ---------------------------------------------------------------------------

def _write_mp3(
    filepath: str,
    title: str,
    artist: str,
    year: str,
    genre: str,
    thumb: bytes | None,
) -> None:
    from mutagen.id3 import (  # type: ignore[import]
        APIC, ID3, ID3NoHeaderError, TALB, TCON, TDRC, TIT2, TPE1,
    )

    try:
        tags = ID3(filepath)
    except ID3NoHeaderError:
        tags = ID3()

    tags["TIT2"] = TIT2(encoding=3, text=title)
    tags["TPE1"] = TPE1(encoding=3, text=artist)
    tags["TALB"] = TALB(encoding=3, text=title)   # album = video title
    tags["TCON"] = TCON(encoding=3, text=genre)
    if year:
        tags["TDRC"] = TDRC(encoding=3, text=year)

    if thumb:
        # Remove any existing cover art before adding the new one
        tags.delall("APIC")
        tags["APIC"] = APIC(
            encoding=3,
            mime="image/jpeg",
            type=3,         # 3 = Cover (front)
            desc="Cover",
            data=thumb,
        )

    tags.save(filepath, v2_version=3)


# ---------------------------------------------------------------------------
# M4A  (iTunes MP4 / AAC)
# ---------------------------------------------------------------------------

def _write_m4a(
    filepath: str,
    title: str,
    artist: str,
    year: str,
    genre: str,
    thumb: bytes | None,
) -> None:
    from mutagen.mp4 import MP4, MP4Cover  # type: ignore[import]

    audio = MP4(filepath)

    audio["\xa9nam"] = [title]    # title
    audio["\xa9ART"] = [artist]   # artist
    audio["\xa9alb"] = [title]    # album = video title
    audio["\xa9gen"] = [genre]    # genre
    if year:
        audio["\xa9day"] = [year]

    if thumb:
        audio["covr"] = [MP4Cover(thumb, imageformat=MP4Cover.FORMAT_JPEG)]

    audio.save()
