"""
PostingOrchestrator — coordinates posting to all enabled platforms for a given ContentItem.
"""
from datetime import datetime
from typing import List, Optional

from src.utils.content_loader import ContentItem
from src.utils.logger import setup_logger

logger = setup_logger(__name__)


class PostingOrchestrator:
    """
    Wires up platform posters and dispatches content to each requested platform.
    Lazy-initializes platform clients so auth only happens when needed.
    """

    def __init__(self, platform_cfg: dict, max_retries: int = 3, retry_delay: float = 30.0):
        self.cfg = platform_cfg
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self._clients = {}

    # ──────────────────────────────────────────────
    # Client builders (lazy initialization)
    # ──────────────────────────────────────────────

    def _get_facebook_client(self):
        if "facebook" not in self._clients:
            from src.auth.meta_auth import MetaAuthenticator
            from src.platforms.facebook import FacebookPoster

            meta_cfg = self.cfg["meta"]
            auth = MetaAuthenticator(
                app_id=meta_cfg["app_id"],
                app_secret=meta_cfg["app_secret"],
                token_file=meta_cfg["token_file"],
            )
            tokens = auth.get_tokens()
            self._clients["facebook"] = FacebookPoster(
                page_access_token=tokens["page_access_token"],
                page_id=tokens["page_id"],
            )
        return self._clients["facebook"]

    def _get_instagram_client(self):
        if "instagram" not in self._clients:
            from src.auth.meta_auth import MetaAuthenticator
            from src.platforms.instagram import InstagramPoster

            meta_cfg = self.cfg["meta"]
            auth = MetaAuthenticator(
                app_id=meta_cfg["app_id"],
                app_secret=meta_cfg["app_secret"],
                token_file=meta_cfg["token_file"],
            )
            tokens = auth.get_tokens()
            ig_id = tokens.get("instagram_account_id")
            if not ig_id:
                raise RuntimeError(
                    "No Instagram Business Account linked to your Facebook Page. "
                    "Connect one in Meta Business Suite."
                )
            self._clients["instagram"] = InstagramPoster(
                page_access_token=tokens["page_access_token"],
                instagram_account_id=ig_id,
            )
        return self._clients["instagram"]

    def _get_tiktok_client(self):
        if "tiktok" not in self._clients:
            from src.auth.tiktok_auth import TikTokAuthenticator
            from src.platforms.tiktok import TikTokPoster

            tt_cfg = self.cfg["tiktok"]
            auth = TikTokAuthenticator(
                client_key=tt_cfg["client_key"],
                client_secret=tt_cfg["client_secret"],
                token_file=tt_cfg["token_file"],
            )
            tokens = auth.get_tokens()
            self._clients["tiktok"] = TikTokPoster(
                access_token=tokens["access_token"],
                open_id=tokens.get("open_id", ""),
            )
        return self._clients["tiktok"]

    def _get_youtube_client(self):
        if "youtube" not in self._clients:
            from src.auth.youtube_auth import YouTubeAuthenticator
            from src.platforms.youtube import YouTubePoster

            yt_cfg = self.cfg["youtube"]
            auth = YouTubeAuthenticator(
                client_id=yt_cfg["client_id"],
                client_secret=yt_cfg["client_secret"],
                token_file=yt_cfg["token_file"],
            )
            creds = auth.get_credentials()
            self._clients["youtube"] = YouTubePoster(
                credentials=creds,
                default_privacy=yt_cfg.get("default_privacy", "public"),
                default_category_id=yt_cfg.get("default_category_id", "22"),
            )
        return self._clients["youtube"]

    # ──────────────────────────────────────────────
    # Dispatch
    # ──────────────────────────────────────────────

    def post_to_platforms(
        self,
        item: ContentItem,
        platforms: List[str],
        scheduled_time: Optional[datetime] = None,
    ) -> dict:
        """
        Post a ContentItem to all specified platforms.

        Args:
            item: The content to post
            platforms: List of platform names: facebook, instagram, youtube, tiktok
            scheduled_time: Optional UTC datetime for scheduling

        Returns:
            dict mapping platform → post_id or error message
        """
        results = {}
        for platform in platforms:
            try:
                logger.info(f"Posting to {platform}: {item.filename}")
                post_id = self._dispatch(platform, item, scheduled_time)
                results[platform] = {"status": "success", "id": post_id}
                logger.info(f"✓ {platform}: {post_id}")
            except Exception as e:
                results[platform] = {"status": "error", "error": str(e)}
                logger.error(f"✗ {platform}: {e}")

        return results

    def _dispatch(self, platform: str, item: ContentItem, scheduled_time: Optional[datetime]) -> str:
        if platform == "facebook":
            return self._get_facebook_client().post(item, scheduled_time)
        elif platform == "instagram":
            return self._get_instagram_client().post(item, scheduled_time=scheduled_time)
        elif platform == "tiktok":
            return self._get_tiktok_client().post(item)
        elif platform == "youtube":
            return self._get_youtube_client().post(item, scheduled_time)
        else:
            raise ValueError(f"Unknown platform: {platform}")
