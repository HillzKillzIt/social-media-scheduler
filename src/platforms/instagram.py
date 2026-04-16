"""
Instagram posting via Meta Graph API (Instagram Content Publishing API).
Supports: photo posts, video/Reel posts.
Note: Instagram scheduling via API requires a Creator/Business account.

Docs: https://developers.facebook.com/docs/instagram-api/guides/content-publishing
"""
import time
from datetime import datetime
from typing import Optional

import requests

from src.utils.content_loader import ContentItem
from src.utils.logger import setup_logger
from src.utils.retry import with_retry

logger = setup_logger(__name__)

GRAPH_API_BASE = "https://graph.facebook.com/v19.0"


class InstagramPoster:
    """Posts content to an Instagram Business/Creator account via Graph API."""

    def __init__(self, page_access_token: str, instagram_account_id: str):
        self.token = page_access_token
        self.ig_account_id = instagram_account_id

    def _api(self, method: str, endpoint: str, **kwargs) -> dict:
        url = f"{GRAPH_API_BASE}/{endpoint}"
        params = kwargs.pop("params", {})
        params["access_token"] = self.token
        resp = getattr(requests, method)(url, params=params, **kwargs)
        resp.raise_for_status()
        return resp.json()

    @with_retry(max_attempts=3, delay_seconds=30)
    def post(self, item: ContentItem, image_url: Optional[str] = None,
             video_url: Optional[str] = None, scheduled_time: Optional[datetime] = None) -> str:
        """
        Publish content to Instagram.

        Instagram Content Publishing API requires publicly accessible media URLs.
        You must host media on a CDN or public storage (e.g., S3, Cloudinary) first.

        Args:
            item: ContentItem with caption and metadata
            image_url: Public URL of the image (for photo posts)
            video_url: Public URL of the video (for Reel posts)
            scheduled_time: If provided, schedule post (Business accounts only)

        Returns:
            Instagram media ID
        """
        if video_url or (item.media_type == "video"):
            return self._post_reel(item, video_url, scheduled_time)
        else:
            return self._post_photo(item, image_url, scheduled_time)

    def _post_photo(self, item: ContentItem, image_url: Optional[str],
                    scheduled_time: Optional[datetime]) -> str:
        if not image_url:
            raise ValueError("Instagram photo posts require a public image_url.")

        # Step 1: Create media container
        container_payload = {
            "image_url": image_url,
            "caption": item.full_caption,
        }

        container = self._api("post", f"{self.ig_account_id}/media", json=container_payload)
        container_id = container["id"]
        logger.debug(f"Instagram: Created media container {container_id}")

        # Step 2: Wait for container to be ready
        self._wait_for_container(container_id)

        # Step 3: Publish
        publish_payload = {"creation_id": container_id}
        if scheduled_time:
            publish_payload["scheduled_publish_time"] = int(scheduled_time.timestamp())

        result = self._api("post", f"{self.ig_account_id}/media_publish", json=publish_payload)
        media_id = result["id"]
        logger.info(f"Instagram: Photo published. ID={media_id}")
        return media_id

    def _post_reel(self, item: ContentItem, video_url: Optional[str],
                   scheduled_time: Optional[datetime]) -> str:
        if not video_url:
            raise ValueError("Instagram Reel posts require a public video_url.")

        # Step 1: Create media container for Reel
        container_payload = {
            "media_type": "REELS",
            "video_url": video_url,
            "caption": item.full_caption,
            "share_to_feed": True,
        }

        container = self._api("post", f"{self.ig_account_id}/media", json=container_payload)
        container_id = container["id"]
        logger.debug(f"Instagram: Created Reel container {container_id}")

        # Step 2: Wait for video processing
        self._wait_for_container(container_id, max_wait=300)

        # Step 3: Publish
        publish_payload = {"creation_id": container_id}
        if scheduled_time:
            publish_payload["scheduled_publish_time"] = int(scheduled_time.timestamp())

        result = self._api("post", f"{self.ig_account_id}/media_publish", json=publish_payload)
        media_id = result["id"]
        logger.info(f"Instagram: Reel published. ID={media_id}")
        return media_id

    def _wait_for_container(self, container_id: str, max_wait: int = 120, interval: int = 5) -> None:
        """Poll until media container status is FINISHED."""
        elapsed = 0
        while elapsed < max_wait:
            status_resp = self._api("get", container_id, params={"fields": "status_code"})
            status = status_resp.get("status_code")
            if status == "FINISHED":
                return
            elif status == "ERROR":
                raise RuntimeError(f"Instagram media container {container_id} failed processing.")
            logger.debug(f"Instagram: Container {container_id} status={status}. Waiting...")
            time.sleep(interval)
            elapsed += interval
        raise TimeoutError(f"Instagram media container {container_id} did not finish in {max_wait}s")
