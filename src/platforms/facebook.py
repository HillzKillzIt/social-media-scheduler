"""
Facebook posting via Meta Graph API.
Supports: photo posts, video posts, scheduled posts.

Docs: https://developers.facebook.com/docs/graph-api/reference/page/feed
"""
import os
import time
from datetime import datetime
from typing import Optional

import requests

from src.utils.content_loader import ContentItem
from src.utils.logger import setup_logger
from src.utils.retry import with_retry

logger = setup_logger(__name__)

GRAPH_API_BASE = "https://graph.facebook.com/v19.0"


class FacebookPoster:
    """Posts content to a Facebook Page via Graph API."""

    def __init__(self, page_access_token: str, page_id: str):
        self.token = page_access_token
        self.page_id = page_id

    def _api(self, method: str, endpoint: str, **kwargs) -> dict:
        url = f"{GRAPH_API_BASE}/{endpoint}"
        params = kwargs.pop("params", {})
        params["access_token"] = self.token
        resp = getattr(requests, method)(url, params=params, **kwargs)
        resp.raise_for_status()
        return resp.json()

    @with_retry(max_attempts=3, delay_seconds=30)
    def post(self, item: ContentItem, scheduled_time: Optional[datetime] = None) -> str:
        """
        Upload and publish (or schedule) a post.

        Args:
            item: ContentItem to post
            scheduled_time: If provided, schedule the post for this UTC datetime

        Returns:
            Post ID string
        """
        if item.media_type == "video":
            return self._post_video(item, scheduled_time)
        elif item.media_type == "image":
            return self._post_photo(item, scheduled_time)
        else:
            return self._post_text(item, scheduled_time)

    def _post_text(self, item: ContentItem, scheduled_time: Optional[datetime]) -> str:
        payload = {"message": item.full_caption}
        if scheduled_time:
            payload["scheduled_publish_time"] = int(scheduled_time.timestamp())
            payload["published"] = False
        data = self._api("post", f"{self.page_id}/feed", json=payload)
        post_id = data.get("id")
        logger.info(f"Facebook: Text post created. ID={post_id}")
        return post_id

    def _post_photo(self, item: ContentItem, scheduled_time: Optional[datetime]) -> str:
        with open(item.file_path, "rb") as f:
            files = {"source": f}
            payload = {"caption": item.full_caption}
            if scheduled_time:
                payload["scheduled_publish_time"] = int(scheduled_time.timestamp())
                payload["published"] = False
            data = self._api("post", f"{self.page_id}/photos", data=payload, files=files)
        post_id = data.get("post_id") or data.get("id")
        logger.info(f"Facebook: Photo post created. ID={post_id}")
        return post_id

    def _post_video(self, item: ContentItem, scheduled_time: Optional[datetime]) -> str:
        """Upload video using resumable upload for large files."""
        file_size = os.path.getsize(item.file_path)

        # Initiate resumable upload
        init_resp = self._api("post", f"{self.page_id}/videos", json={
            "upload_phase": "start",
            "file_size": file_size,
        })
        upload_session_id = init_resp["upload_session_id"]
        start_offset = int(init_resp["start_offset"])
        end_offset = int(init_resp["end_offset"])

        # Transfer video in chunks
        with open(item.file_path, "rb") as f:
            while start_offset < file_size:
                f.seek(start_offset)
                chunk = f.read(end_offset - start_offset)
                transfer_resp = requests.post(
                    f"{GRAPH_API_BASE}/{self.page_id}/videos",
                    params={"access_token": self.token},
                    data={
                        "upload_phase": "transfer",
                        "upload_session_id": upload_session_id,
                        "start_offset": start_offset,
                    },
                    files={"video_file_chunk": chunk},
                )
                transfer_resp.raise_for_status()
                tr = transfer_resp.json()
                start_offset = int(tr["start_offset"])
                end_offset = int(tr["end_offset"])

        # Finish upload
        finish_payload = {
            "upload_phase": "finish",
            "upload_session_id": upload_session_id,
            "description": item.full_caption,
            "title": item.title,
        }
        if scheduled_time:
            finish_payload["scheduled_publish_time"] = int(scheduled_time.timestamp())
            finish_payload["published"] = False

        finish_resp = self._api("post", f"{self.page_id}/videos", json=finish_payload)
        video_id = finish_resp.get("video_id")
        logger.info(f"Facebook: Video post created. ID={video_id}")
        return video_id
