"""Content folder scanner — discovers media files and their companion captions."""
import os
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from src.utils.logger import setup_logger

logger = setup_logger(__name__)

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}


@dataclass
class ContentItem:
    """Represents a single piece of content ready for posting."""
    file_path: str
    media_type: str          # "image" | "video"
    caption: str = ""
    hashtags: List[str] = field(default_factory=list)
    title: str = ""          # Used for YouTube
    thumbnail_path: Optional[str] = None
    metadata: dict = field(default_factory=dict)

    @property
    def full_caption(self) -> str:
        """Returns caption with appended hashtags."""
        if self.hashtags:
            tag_str = " ".join(f"#{t.lstrip('#')}" for t in self.hashtags)
            return f"{self.caption}\n\n{tag_str}".strip()
        return self.caption

    @property
    def filename(self) -> str:
        return Path(self.file_path).name


def _load_caption_file(media_path: str) -> dict:
    """
    Look for a companion caption file alongside the media file.
    Supports:
      - <name>.txt      → plain text caption
      - <name>.json     → {"caption": "...", "hashtags": [...], "title": "..."}
    """
    base = os.path.splitext(media_path)[0]
    data = {}

    # Try JSON first (richer metadata)
    json_path = base + ".json"
    if os.path.exists(json_path):
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            logger.debug(f"Loaded JSON caption: {json_path}")
        except Exception as e:
            logger.warning(f"Could not parse caption JSON {json_path}: {e}")

    # Fallback to plain text
    if not data:
        txt_path = base + ".txt"
        if os.path.exists(txt_path):
            with open(txt_path, "r", encoding="utf-8") as f:
                data = {"caption": f.read().strip()}
            logger.debug(f"Loaded TXT caption: {txt_path}")

    return data


def scan_content_folder(folder_path: str) -> List[ContentItem]:
    """
    Scan a folder for uploadable media files and their captions.

    Args:
        folder_path: Path to the content directory

    Returns:
        List of ContentItem objects sorted by filename
    """
    folder = Path(folder_path)
    if not folder.exists():
        raise FileNotFoundError(f"Content folder not found: {folder_path}")

    items = []
    for entry in sorted(folder.iterdir()):
        if not entry.is_file():
            continue
        ext = entry.suffix.lower()
        if ext in IMAGE_EXTENSIONS:
            media_type = "image"
        elif ext in VIDEO_EXTENSIONS:
            media_type = "video"
        else:
            continue  # Skip non-media files

        caption_data = _load_caption_file(str(entry))

        # Look for thumbnail (video_name_thumb.jpg or video_name.jpg next to video)
        thumb = None
        for thumb_ext in [".jpg", ".jpeg", ".png"]:
            candidate = str(entry.with_suffix("")) + "_thumb" + thumb_ext
            if os.path.exists(candidate):
                thumb = candidate
                break

        item = ContentItem(
            file_path=str(entry.resolve()),
            media_type=media_type,
            caption=caption_data.get("caption", ""),
            hashtags=caption_data.get("hashtags", []),
            title=caption_data.get("title", entry.stem.replace("_", " ").title()),
            thumbnail_path=thumb,
            metadata=caption_data.get("metadata", {}),
        )
        items.append(item)
        logger.debug(f"Found content: {entry.name} ({media_type})")

    logger.info(f"Scanned {len(items)} content items from {folder_path}")
    return items
