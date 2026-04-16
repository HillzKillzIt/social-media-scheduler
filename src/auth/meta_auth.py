"""
Meta (Facebook + Instagram) OAuth 2.0 authentication.
Uses the System User / Manual OAuth flow for long-lived page tokens.

Docs:
  https://developers.facebook.com/docs/facebook-login/guides/access-tokens
  https://developers.facebook.com/docs/instagram-api/getting-started
"""
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs, urlencode
import requests

from src.auth.token_store import TokenStore
from src.utils.logger import setup_logger

logger = setup_logger(__name__)

META_AUTH_URL = "https://www.facebook.com/v19.0/dialog/oauth"
META_TOKEN_URL = "https://graph.facebook.com/v19.0/oauth/access_token"
META_LONG_LIVED_URL = "https://graph.facebook.com/v19.0/oauth/access_token"
REDIRECT_URI = "http://localhost:8765/callback"
SCOPES = [
    "pages_manage_posts",
    "pages_read_engagement",
    "instagram_basic",
    "instagram_content_publish",
    "pages_show_list",
]


class _OAuthCallbackHandler(BaseHTTPRequestHandler):
    """Minimal HTTP handler to capture the OAuth callback code."""
    auth_code = None

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/callback":
            params = parse_qs(parsed.query)
            _OAuthCallbackHandler.auth_code = params.get("code", [None])[0]
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"<h2>Authentication successful! You can close this tab.</h2>")
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, *args):
        pass  # Suppress HTTP server logs


class MetaAuthenticator:
    """Handles OAuth flow and token management for Meta Graph API."""

    def __init__(self, app_id: str, app_secret: str, token_file: str):
        self.app_id = app_id
        self.app_secret = app_secret
        self.store = TokenStore(token_file)

    def authenticate(self, force: bool = False) -> dict:
        """
        Run the OAuth flow if tokens are missing or force=True.

        Returns:
            dict with access_token, page_id, instagram_account_id, etc.
        """
        tokens = self.store.load()
        if tokens and not force:
            # Check if long-lived token is still valid (they expire in ~60 days)
            logger.info("Meta: Using stored tokens")
            return tokens

        logger.info("Meta: Starting OAuth flow...")
        auth_url = (
            f"{META_AUTH_URL}?"
            + urlencode({
                "client_id": self.app_id,
                "redirect_uri": REDIRECT_URI,
                "scope": ",".join(SCOPES),
                "response_type": "code",
            })
        )

        print(f"\n[Meta Auth] Opening browser. If it doesn't open, visit:\n{auth_url}\n")
        webbrowser.open(auth_url)

        # Start local callback server
        server = HTTPServer(("localhost", 8765), _OAuthCallbackHandler)
        logger.info("Waiting for Meta OAuth callback on http://localhost:8765 ...")
        while _OAuthCallbackHandler.auth_code is None:
            server.handle_request()

        code = _OAuthCallbackHandler.auth_code
        _OAuthCallbackHandler.auth_code = None

        # Exchange code for short-lived token
        resp = requests.get(META_TOKEN_URL, params={
            "client_id": self.app_id,
            "client_secret": self.app_secret,
            "redirect_uri": REDIRECT_URI,
            "code": code,
        })
        resp.raise_for_status()
        short_token = resp.json()["access_token"]

        # Exchange for long-lived token
        resp = requests.get(META_LONG_LIVED_URL, params={
            "grant_type": "fb_exchange_token",
            "client_id": self.app_id,
            "client_secret": self.app_secret,
            "fb_exchange_token": short_token,
        })
        resp.raise_for_status()
        long_token = resp.json()["access_token"]

        # Fetch pages and Instagram accounts
        pages_resp = requests.get(
            f"https://graph.facebook.com/v19.0/me/accounts",
            params={"access_token": long_token}
        )
        pages_resp.raise_for_status()
        pages = pages_resp.json().get("data", [])

        if not pages:
            raise RuntimeError("No Facebook Pages found. Make sure your app has the right permissions.")

        # Use first page (can be expanded to multi-page selection)
        page = pages[0]
        page_token = page["access_token"]
        page_id = page["id"]

        # Get linked Instagram Business Account
        ig_resp = requests.get(
            f"https://graph.facebook.com/v19.0/{page_id}",
            params={"fields": "instagram_business_account", "access_token": page_token}
        )
        ig_resp.raise_for_status()
        ig_data = ig_resp.json()
        instagram_account_id = (
            ig_data.get("instagram_business_account", {}).get("id")
        )

        tokens = {
            "long_lived_token": long_token,
            "page_access_token": page_token,
            "page_id": page_id,
            "instagram_account_id": instagram_account_id,
            "obtained_at": time.time(),
        }
        self.store.save(tokens)
        logger.info(f"Meta: Authenticated. Page ID={page_id}, IG Account={instagram_account_id}")
        return tokens

    def get_tokens(self) -> dict:
        """Return stored tokens, raising if not authenticated."""
        tokens = self.store.load()
        if not tokens:
            raise RuntimeError("Meta tokens not found. Run: python main.py auth --platform facebook")
        return tokens
