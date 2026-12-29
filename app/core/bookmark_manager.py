"""
BookmarkManager — persists URL bookmarks to ~/.tubegrab/bookmarks.json.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.models.bookmark import Bookmark
from app.utils.logger import get_logger

logger = get_logger("core.bookmark_manager")

_DATA_DIR = Path.home() / ".tubegrab"
_BOOKMARKS_FILE = _DATA_DIR / "bookmarks.json"


class BookmarkManager:
    """Manages persistence of URL bookmarks."""

    def __init__(self) -> None:
        self._path: Path = _BOOKMARKS_FILE
        self._bookmarks: list[Bookmark] = []

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def load(self) -> None:
        """Load bookmarks from disk.  Silently ignores missing/corrupt files."""
        try:
            if not self._path.exists():
                logger.debug("No bookmarks file at %s", self._path)
                return
            with self._path.open("r", encoding="utf-8") as fh:
                raw: list[dict] = json.load(fh)
            items: list[Bookmark] = []
            for entry in raw:
                try:
                    items.append(Bookmark.from_dict(entry))
                except (KeyError, TypeError) as exc:
                    logger.warning("Skipping malformed bookmark entry: %s", exc)
            self._bookmarks = items
            logger.debug("Bookmarks loaded — %d items", len(self._bookmarks))
        except (json.JSONDecodeError, OSError) as exc:
            logger.warning("Failed to load bookmarks (%s); starting fresh", exc)
            self._bookmarks = []

    def save(self) -> None:
        """Persist current bookmarks to disk."""
        try:
            _DATA_DIR.mkdir(parents=True, exist_ok=True)
            data = [bm.to_dict() for bm in self._bookmarks]
            with self._path.open("w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2, ensure_ascii=False)
            logger.debug("Bookmarks saved — %d items", len(self._bookmarks))
        except OSError as exc:
            logger.error("Failed to save bookmarks: %s", exc)

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------

    def add(self, bm: Bookmark) -> None:
        self._bookmarks.append(bm)
        self.save()
        logger.info("Bookmark added — %s", bm.name)

    def remove(self, bookmark_id: str) -> None:
        before = len(self._bookmarks)
        self._bookmarks = [b for b in self._bookmarks if b.bookmark_id != bookmark_id]
        if len(self._bookmarks) < before:
            self.save()
            logger.info("Bookmark removed — id=%s", bookmark_id)

    def update(self, bm: Bookmark) -> None:
        for i, existing in enumerate(self._bookmarks):
            if existing.bookmark_id == bm.bookmark_id:
                self._bookmarks[i] = bm
                self.save()
                logger.info("Bookmark updated — %s", bm.name)
                return

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def get_all(self) -> list[Bookmark]:
        return list(self._bookmarks)

    def get_by_id(self, bookmark_id: str) -> Bookmark | None:
        return next((b for b in self._bookmarks if b.bookmark_id == bookmark_id), None)

    def has_url(self, url: str) -> bool:
        """Return True if any bookmark already uses *url*."""
        return any(b.url == url for b in self._bookmarks)

    def get_all_tags(self) -> list[str]:
        """Return a sorted, deduplicated list of every tag in use."""
        tags: set[str] = set()
        for bm in self._bookmarks:
            tags.update(bm.tags)
        return sorted(tags)
