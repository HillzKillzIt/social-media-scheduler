"""
YouTube video uploading and scheduling via YouTube Data API v3.
Supports: video upload, scheduled publishing, thumbnail setting.

Docs:
  https://developers.google.com/youtube/v3/guides/uploading_a_video
  https://developers.google.com/youtube/v3/docs/videos/insert
"""
import os
from datetime import datetime, timezone
from typing import Optional

from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google.oauth2.credentials import Credentials

from src.utils.content_loader import ContentItem
from src.utils.logger import setup_logger
from src.utils.retry import with_retry

logger = setup_logger(__name__)

YOUTUBE_API_SERVICE = "youtube"
YOUTUBE_API_VERSION = "v3"
CHUNK_SIZE = 10 * 1024 * 1024  # 10 MB


class YouTubePoster:
    """Uploads and schedules videos to YouTube via Data API v3."""

    def __init__(
        self,
        credentials: Credentials,
        default_privacy: str = "public",
        default_category_id: str = "22",
        default_language: str = "en",
    ):
        self.credentials = credentials
        self.default_privacy = default_privacy
        self.default_category_id = default_category_id
        self.default_language = default_language
        self._service = None

    @property
    def service(self):
        if self._service is None:
            self._service = build(
                YOUTUBE_API_SERVICE,
                YOUTUBE_API_VERSION,
                credentials=self.credentials,
            )
        return self._service

    @with_retry(max_attempts=3, delay_seconds=30)
    def post(self, item: ContentItem, scheduled_time: Optional[datetime] = None) -> str:
        """
        Upload a video to YouTube, optionally scheduling it for later.

        Args:
            item: ContentItem (must be a video)
            scheduled_time: UTC datetime to publish; if None, uses default_privacy setting

        Returns:
            YouTube video ID string
        """
        if item.media_type != "video":
            raise ValueError("YouTube poster only supports video uploads.")

        # Determine privacy and publish time
        if scheduled_time:
            status = {
                "privacyStatus": "private",
                "publishAt": scheduled_time.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
        else:
            status = {"privacyStatus": self.default_privacy}

        body = {
            "snippet": {
                "title": item.title[:100],  # YouTube title max 100 chars
                "description": item.full_caption,
                "categoryId": item.metadata.get("category_id", self.default_category_id),
                "defaultLanguage": self.default_language,
                "tags": item.hashtags,
            },
            "status": status,
        }

        file_size = os.path.getsize(item.file_path)
        mimetype = self._detect_mimetype(item.file_path)

        media = MediaFileUpload(
            item.file_path,
            mimetype=mimetype,
            chunksize=CHUNK_SIZE,
            resumable=True,
        )

        insert_request = self.service.videos().insert(
            part="snippet,status",
            body=body,
            media_body=media,
        )

        video_id = self._resumable_upload(insert_request, item.filename)

        # Set thumbnail if available
        if item.thumbnail_path and os.path.exists(item.thumbnail_path):
            self._set_thumbnail(video_id, item.thumbnail_path)

        scheduled_str = scheduled_time.isoformat() if scheduled_time else "immediate"
        logger.info(f"YouTube: Video uploaded. ID={video_id} | Scheduled={scheduled_str}")
        return video_id

    def _resumable_upload(self, insert_request, filename: str) -> str:
        """Execute a resumable upload with progress logging."""
        response = None
        error_count = 0
        max_errors = 10

        while response is None:
            try:
                status, response = insert_request.next_chunk()
                if status:
                    progress = int(status.progress() * 100)
                    logger.debug(f"YouTube: Uploading {filename} — {progress}%")
            except Exception as e:
                error_count += 1
                if error_count > max_errors:
                    raise
                logger.warning(f"YouTube: Upload error (attempt {error_count}): {e}. Retrying chunk...")

        return response["id"]

    def _set_thumbnail(self, video_id: str, thumbnail_path: str) -> None:
        """Upload a custom thumbnail for a video."""
        try:
            media = MediaFileUpload(thumbnail_path, mimetype="image/jpeg")
            self.service.thumbnails().set(videoId=video_id, media_body=media).execute()
            logger.info(f"YouTube: Thumbnail set for video {video_id}")
        except Exception as e:
            logger.warning(f"YouTube: Could not set thumbnail for {video_id}: {e}")

    @staticmethod
    def _detect_mimetype(file_path: str) -> str:
        ext = os.path.splitext(file_path)[1].lower()
        mimetypes = {
            ".mp4": "video/mp4",
            ".mov": "video/quicktime",
            ".avi": "video/x-msvideo",
            ".mkv": "video/x-matroska",
            ".webm": "video/webm",
        }
        return mimetypes.get(ext, "video/mp4")
