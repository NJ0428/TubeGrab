"""
ChannelFetcher — fetches video list from a YouTube channel using yt-dlp.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from app.models.channel_subscription import ChannelSubscription
from app.utils.logger import get_logger

logger = get_logger("core.channel_fetcher")


@dataclass
class ChannelEntry:
    """A single video entry from a channel."""
    video_id: str
    url: str
    title: str
    duration: int = 0
    thumbnail_url: str = ""


class ChannelFetcher:
    """Fetches video lists from YouTube channels via yt-dlp."""

    def fetch_new_videos(
        self,
        subscription: ChannelSubscription,
        progress_callback: Callable[[int, int], None] | None = None,
    ) -> list[ChannelEntry]:
        """Fetch videos from the channel, returning only entries not in last_video_ids.

        Args:
            subscription:      The channel to fetch.
            progress_callback: Optional (current, total) progress callback.

        Returns:
            List of new ChannelEntry objects ready to download.
        """
        try:
            import yt_dlp  # type: ignore[import]
        except ImportError as exc:
            raise RuntimeError("yt-dlp is not installed") from exc

        opts = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": "in_playlist",
            "playlist_items": f"1:{subscription.max_videos}",
        }

        logger.info(
            "Fetching channel: %s (max=%d)", subscription.url, subscription.max_videos
        )

        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(subscription.url, download=False)

        if not info:
            raise ValueError("Failed to fetch channel info")

        entries_raw = info.get("entries") or []
        known_ids = set(subscription.last_video_ids)
        total = len(entries_raw)
        new_entries: list[ChannelEntry] = []

        for i, entry in enumerate(entries_raw):
            if progress_callback:
                progress_callback(i + 1, total)

            if not entry:
                continue

            video_id = entry.get("id") or ""
            if video_id and video_id in known_ids:
                logger.debug("Skipping already-queued video: %s", video_id)
                continue

            url = (
                entry.get("url")
                or entry.get("webpage_url")
                or (f"https://www.youtube.com/watch?v={video_id}" if video_id else "")
            )
            if not url:
                continue

            new_entries.append(ChannelEntry(
                video_id=video_id,
                url=url,
                title=entry.get("title") or video_id or url,
                duration=int(entry.get("duration") or 0),
                thumbnail_url=entry.get("thumbnail") or "",
            ))

        logger.info(
            "Channel %s: %d new videos (of %d fetched)",
            subscription.name,
            len(new_entries),
            total,
        )
        return new_entries

    def fetch_channel_info(self, url: str) -> tuple[str, str]:
        """Fetch channel display name and ID.

        Args:
            url: Channel URL.

        Returns:
            (channel_name, channel_id) tuple.
        """
        try:
            import yt_dlp  # type: ignore[import]
        except ImportError as exc:
            raise RuntimeError("yt-dlp is not installed") from exc

        opts = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": True,
            "playlist_items": "1",
        }

        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)

        if not info:
            return ("Unknown Channel", "")

        name = (
            info.get("channel")
            or info.get("uploader")
            or info.get("title")
            or "Unknown Channel"
        )
        channel_id = info.get("channel_id") or info.get("id") or ""
        return (name, channel_id)
