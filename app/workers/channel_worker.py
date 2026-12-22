"""
Channel workers — QThread workers for channel operations.
"""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from app.core.channel_fetcher import ChannelEntry, ChannelFetcher
from app.models.channel_subscription import ChannelSubscription
from app.utils.logger import get_logger

logger = get_logger("workers.channel_worker")


class ChannelFetchWorker(QThread):
    """Fetches new videos for a single subscription in a background thread.

    Signals:
        finished: (subscription_url, entries) on success.
        error:    (subscription_url, error_message) on failure.
        progress: (current, total) while fetching entries.
    """

    finished: Signal = Signal(str, list)
    error: Signal = Signal(str, str)
    progress: Signal = Signal(int, int)

    def __init__(self, subscription: ChannelSubscription, parent=None) -> None:
        super().__init__(parent)
        self._subscription = subscription

    def run(self) -> None:
        url = self._subscription.url
        logger.debug("ChannelFetchWorker started for: %s", url)
        try:
            fetcher = ChannelFetcher()
            entries = fetcher.fetch_new_videos(
                self._subscription,
                progress_callback=lambda cur, tot: self.progress.emit(cur, tot),
            )
            self.finished.emit(url, entries)
        except Exception as exc:
            logger.error("ChannelFetchWorker error for %s: %s", url, exc)
            self.error.emit(url, str(exc))


class ChannelInfoWorker(QThread):
    """Fetches channel name and ID for a URL in a background thread.

    Signals:
        finished: (channel_name, channel_id) on success.
        error:    (error_message) on failure.
    """

    finished: Signal = Signal(str, str)
    error: Signal = Signal(str)

    def __init__(self, url: str, parent=None) -> None:
        super().__init__(parent)
        self._url = url

    def run(self) -> None:
        logger.debug("ChannelInfoWorker started for: %s", self._url)
        try:
            fetcher = ChannelFetcher()
            name, channel_id = fetcher.fetch_channel_info(self._url)
            self.finished.emit(name, channel_id)
        except Exception as exc:
            logger.error("ChannelInfoWorker error: %s", exc)
            self.error.emit(str(exc))
