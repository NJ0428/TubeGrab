"""
SubscriptionManager — persists channel subscriptions to disk.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.models.channel_subscription import ChannelSubscription
from app.utils.logger import get_logger

logger = get_logger("core.subscription_manager")

_SUBSCRIPTIONS_FILE = Path.home() / ".tubegrab" / "subscriptions.json"


class SubscriptionManager:
    def __init__(self) -> None:
        self._subscriptions: list[ChannelSubscription] = []
        self._load()

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def _load(self) -> None:
        try:
            if _SUBSCRIPTIONS_FILE.exists():
                with open(_SUBSCRIPTIONS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self._subscriptions = [ChannelSubscription.from_dict(item) for item in data]
                logger.debug("Loaded %d subscriptions", len(self._subscriptions))
        except Exception as exc:
            logger.error("Failed to load subscriptions: %s", exc)
            self._subscriptions = []

    def save(self) -> None:
        try:
            _SUBSCRIPTIONS_FILE.parent.mkdir(parents=True, exist_ok=True)
            with open(_SUBSCRIPTIONS_FILE, "w", encoding="utf-8") as f:
                json.dump(
                    [s.to_dict() for s in self._subscriptions],
                    f,
                    ensure_ascii=False,
                    indent=2,
                )
        except Exception as exc:
            logger.error("Failed to save subscriptions: %s", exc)

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------

    def get_all(self) -> list[ChannelSubscription]:
        return list(self._subscriptions)

    def add(self, subscription: ChannelSubscription) -> None:
        self._subscriptions.append(subscription)
        self.save()

    def remove(self, url: str) -> None:
        self._subscriptions = [s for s in self._subscriptions if s.url != url]
        self.save()

    def update(self, subscription: ChannelSubscription) -> None:
        for i, s in enumerate(self._subscriptions):
            if s.url == subscription.url:
                self._subscriptions[i] = subscription
                self.save()
                return
        logger.warning("update called for unknown url: %s", subscription.url)

    def get_by_url(self, url: str) -> ChannelSubscription | None:
        for s in self._subscriptions:
            if s.url == url:
                return s
        return None
