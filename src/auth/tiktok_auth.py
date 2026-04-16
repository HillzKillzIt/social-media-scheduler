"""
TikTok OAuth 2.0 authentication for Content Posting API.

Docs:
  https://developers.tiktok.com/doc/login-kit-web
  https://developers.tiktok.com/doc/content-posting-api-get-started
"""
import hashlib
import os
import secrets
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs, urlencode

import requests

from src.auth.token_store import TokenStore
from src.utils.logger import setup_logger

logger = setup_logger(__name__)

TIKTOK_AUTH_URL = "https://www.tiktok.com/v2/auth/authorize/"
TIKTOK_TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
TIKTOK_REFRESH_URL = "https://open.tiktokapis.com/v2/oauth/token/"
REDIRECT_URI = "http://localhost:8766/callback"
SCOPES = "user.info.basic,video.upload,video.publish"


class _OAuthCallbackHandler(BaseHTTPRequestHandler):
    auth_code = None
    state_received = None

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/callback":
            params = parse_qs(parsed.query)
            _OAuthCallbackHandler.auth_code = params.get("code", [None])[0]
            _OAuthCallbackHandler.state_received = params.get("state", [None])[0]
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"<h2>TikTok authentication successful! You can close this tab.</h2>")
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, *args):
        pass


class TikTokAuthenticator:
    """Handles OAuth 2.0 (PKCE) flow and token management for TikTok Content Posting API."""

    def __init__(self, client_key: str, client_secret: str, token_file: str):
        self.client_key = client_key
        self.client_secret = client_secret
        self.store = TokenStore(token_file)

    def _build_pkce(self):
        """Generate PKCE code_verifier and code_challenge."""
        verifier = secrets.token_urlsafe(64)
        challenge = hashlib.sha256(verifier.encode()).digest()
        import base64
        challenge_b64 = base64.urlsafe_b64encode(challenge).rstrip(b"=").decode()
        return verifier, challenge_b64

    def authenticate(self, force: bool = False) -> dict:
        """
        Run TikTok OAuth PKCE flow.

        Returns:
            dict with access_token, refresh_token, open_id, expires_in, etc.
        """
        tokens = self.store.load()
        if tokens and not force:
            # Refresh if access token is close to expiry (within 1 hour)
            if tokens.get("obtained_at", 0) + tokens.get("expires_in", 0) - 3600 > time.time():
                logger.info("TikTok: Using stored tokens")
                return tokens
            # Try to refresh
            try:
                return self._refresh_token(tokens)
            except Exception as e:
                logger.warning(f"TikTok token refresh failed: {e}. Re-authenticating...")

        logger.info("TikTok: Starting OAuth PKCE flow...")
        state = secrets.token_urlsafe(16)
        verifier, challenge = self._build_pkce()

        auth_url = (
            TIKTOK_AUTH_URL + "?"
            + urlencode({
                "client_key": self.client_key,
                "response_type": "code",
                "scope": SCOPES,
                "redirect_uri": REDIRECT_URI,
                "state": state,
                "code_challenge": challenge,
                "code_challenge_method": "S256",
            })
        )

        print(f"\n[TikTok Auth] Opening browser. If it doesn't open, visit:\n{auth_url}\n")
        webbrowser.open(auth_url)

        server = HTTPServer(("localhost", 8766), _OAuthCallbackHandler)
        logger.info("Waiting for TikTok OAuth callback on http://localhost:8766 ...")
        while _OAuthCallbackHandler.auth_code is None:
            server.handle_request()

        code = _OAuthCallbackHandler.auth_code
        received_state = _OAuthCallbackHandler.state_received
        _OAuthCallbackHandler.auth_code = None

        if received_state != state:
            raise RuntimeError("TikTok OAuth state mismatch — possible CSRF attack.")

        resp = requests.post(TIKTOK_TOKEN_URL, data={
            "client_key": self.client_key,
            "client_secret": self.client_secret,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": REDIRECT_URI,
            "code_verifier": verifier,
        }, headers={"Content-Type": "application/x-www-form-urlencoded"})
        resp.raise_for_status()
        data = resp.json().get("data", resp.json())

        tokens = {**data, "obtained_at": time.time()}
        self.store.save(tokens)
        logger.info(f"TikTok: Authenticated. open_id={data.get('open_id')}")
        return tokens

    def _refresh_token(self, tokens: dict) -> dict:
        resp = requests.post(TIKTOK_REFRESH_URL, data={
            "client_key": self.client_key,
            "client_secret": self.client_secret,
            "grant_type": "refresh_token",
            "refresh_token": tokens["refresh_token"],
        }, headers={"Content-Type": "application/x-www-form-urlencoded"})
        resp.raise_for_status()
        data = resp.json().get("data", resp.json())
        new_tokens = {**tokens, **data, "obtained_at": time.time()}
        self.store.save(new_tokens)
        logger.info("TikTok: Token refreshed successfully")
        return new_tokens

    def get_tokens(self) -> dict:
        tokens = self.store.load()
        if not tokens:
            raise RuntimeError("TikTok tokens not found. Run: python main.py auth --platform tiktok")
        return tokens
