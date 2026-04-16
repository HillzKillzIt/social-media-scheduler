"""
YouTube (Google) OAuth 2.0 authentication using google-auth-oauthlib.

Docs:
  https://developers.google.com/youtube/v3/guides/auth/server-side-web-apps
  https://developers.google.com/youtube/v3/guides/uploading_a_video
"""
import json
import os
import time

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow

from src.auth.token_store import TokenStore
from src.utils.logger import setup_logger

logger = setup_logger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
]


class YouTubeAuthenticator:
    """Handles OAuth 2.0 flow and token management for YouTube Data API v3."""

    def __init__(self, client_id: str, client_secret: str, token_file: str):
        self.client_id = client_id
        self.client_secret = client_secret
        self.store = TokenStore(token_file)
        self._client_config = {
            "installed": {
                "client_id": client_id,
                "client_secret": client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": ["urn:ietf:wg:oauth:2.0:oob", "http://localhost"],
            }
        }

    def authenticate(self, force: bool = False) -> Credentials:
        """
        Authenticate with Google and return valid Credentials.

        Returns:
            google.oauth2.credentials.Credentials
        """
        creds = None
        token_data = self.store.load()

        if token_data and not force:
            creds = Credentials(
                token=token_data.get("token"),
                refresh_token=token_data.get("refresh_token"),
                token_uri=token_data.get("token_uri", "https://oauth2.googleapis.com/token"),
                client_id=self.client_id,
                client_secret=self.client_secret,
                scopes=SCOPES,
            )

        if creds and creds.valid:
            logger.info("YouTube: Using stored credentials")
            return creds

        if creds and creds.expired and creds.refresh_token:
            logger.info("YouTube: Refreshing expired credentials...")
            creds.refresh(Request())
            self._save_credentials(creds)
            return creds

        logger.info("YouTube: Starting OAuth flow...")
        flow = InstalledAppFlow.from_client_config(self._client_config, SCOPES)
        creds = flow.run_local_server(port=8767, prompt="consent")
        self._save_credentials(creds)
        logger.info("YouTube: Authenticated successfully")
        return creds

    def _save_credentials(self, creds: Credentials) -> None:
        self.store.save({
            "token": creds.token,
            "refresh_token": creds.refresh_token,
            "token_uri": creds.token_uri,
            "expiry": creds.expiry.isoformat() if creds.expiry else None,
            "obtained_at": time.time(),
        })

    def get_credentials(self) -> Credentials:
        """Return valid credentials, raising if not authenticated."""
        token_data = self.store.load()
        if not token_data:
            raise RuntimeError("YouTube credentials not found. Run: python main.py auth --platform youtube")

        creds = Credentials(
            token=token_data.get("token"),
            refresh_token=token_data.get("refresh_token"),
            token_uri=token_data.get("token_uri", "https://oauth2.googleapis.com/token"),
            client_id=self.client_id,
            client_secret=self.client_secret,
            scopes=SCOPES,
        )

        # Auto-refresh if expired
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            self._save_credentials(creds)

        return creds
