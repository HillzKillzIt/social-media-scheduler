"""
TikTok video posting via Content Posting API.
Supports: direct post and upload-to-inbox (draft) flows.

Docs:
  https://developers.tiktok.com/doc/content-posting-api-reference-direct-post
  https://developers.tiktok.com/doc/content-posting-api-media-transfer-guide
"""
import os
import time
from typing import Optional

import requests

from src.utils.content_loader import ContentItem
from src.utils.logger import setup_logger
from src.utils.retry import with_retry

logger = setup_logger(__name__)

TIKTOK_API_BASE = "https://open.tiktokapis.com/v2"
CHUNK_SIZE = 10 * 1024 * 1024  # 10 MB chunks


class TikTokPoster:
    """Posts video content to TikTok via Content Posting API."""

    def __init__(self, access_token: str, open_id: str):
        self.access_token = access_token
        self.open_id = open_id

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json; charset=UTF-8",
        }

    @with_retry(max_attempts=3, delay_seconds=30)
    def post(self, item: ContentItem, post_to_inbox: bool = False) -> str:
        """
        Upload and publish a video to TikTok.

        Args:
            item: ContentItem (must be a video)
            post_to_inbox: If True, post to creator's inbox (draft) instead of publishing directly

        Returns:
            publish_id string
        """
        if item.media_type != "video":
            raise ValueError("TikTok only supports video uploads.")

        file_size = os.path.getsize(item.file_path)
        chunk_count = max(1, (file_size + CHUNK_SIZE - 1) // CHUNK_SIZE)

        # Step 1: Initialize upload
        post_info = {
            "title": item.title[:150],  # TikTok title max 150 chars
            "privacy_level": "PUBLIC_TO_EVERYONE",
            "disable_duet": False,
            "disable_comment": False,
            "disable_stitch": False,
            "video_cover_timestamp_ms": 1000,
        }

        source = "INBOX" if post_to_inbox else "FILE_UPLOAD"
        init_payload = {
            "post_info": post_info,
            "source_info": {
                "source": source,
                "video_size": file_size,
                "chunk_size": CHUNK_SIZE,
                "total_chunk_count": chunk_count,
            },
        }

        endpoint = "post/video/inbox/" if post_to_inbox else "post/video/init/"
        init_resp = requests.post(
            f"{TIKTOK_API_BASE}/{endpoint}",
            headers=self._headers(),
            json=init_payload,
        )
        init_resp.raise_for_status()
        init_data = init_resp.json().get("data", {})
        publish_id = init_data["publish_id"]
        upload_url = init_data["upload_url"]
        logger.debug(f"TikTok: Initialized upload. publish_id={publish_id}")

        # Step 2: Upload chunks
        with open(item.file_path, "rb") as f:
            for chunk_index in range(chunk_count):
                chunk_data = f.read(CHUNK_SIZE)
                actual_size = len(chunk_data)
                start_byte = chunk_index * CHUNK_SIZE
                end_byte = start_byte + actual_size - 1

                upload_resp = requests.put(
                    upload_url,
                    headers={
                        "Content-Range": f"bytes {start_byte}-{end_byte}/{file_size}",
                        "Content-Length": str(actual_size),
                        "Content-Type": "video/mp4",
                    },
                    data=chunk_data,
                )
                upload_resp.raise_for_status()
                logger.debug(f"TikTok: Uploaded chunk {chunk_index + 1}/{chunk_count}")

        # Step 3: Poll for status
        if not post_to_inbox:
            self._wait_for_publish(publish_id)

        logger.info(f"TikTok: Video posted. publish_id={publish_id}")
        return publish_id

    def _wait_for_publish(self, publish_id: str, max_wait: int = 300, interval: int = 10) -> None:
        """Poll TikTok publish status until PUBLISH_COMPLETE."""
        elapsed = 0
        while elapsed < max_wait:
            status_resp = requests.post(
                f"{TIKTOK_API_BASE}/post/publish/status/fetch/",
                headers=self._headers(),
                json={"publish_id": publish_id},
            )
            status_resp.raise_for_status()
            status_data = status_resp.json().get("data", {})
            status = status_data.get("status")

            if status == "PUBLISH_COMPLETE":
                logger.info(f"TikTok: publish_id={publish_id} published successfully")
                return
            elif status in ("FAILED", "PUBLISH_FAILED"):
                fail_reason = status_data.get("fail_reason", "Unknown")
                raise RuntimeError(f"TikTok publish failed: {fail_reason}")

            logger.debug(f"TikTok: Status={status}. Waiting {interval}s...")
            time.sleep(interval)
            elapsed += interval

        raise TimeoutError(f"TikTok publish did not complete within {max_wait}s")
