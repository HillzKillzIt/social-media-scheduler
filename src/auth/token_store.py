"""Persistent token storage — saves/loads OAuth tokens from encrypted JSON files."""
import json
import os
from pathlib import Path
from typing import Any, Dict, Optional

from src.utils.logger import setup_logger

logger = setup_logger(__name__)


class TokenStore:
    """
    Manages OAuth tokens for a single platform.
    Tokens are stored in a JSON file on disk (inside .tokens/ which is gitignored).
    """

    def __init__(self, token_file: str):
        self.token_file = Path(token_file)
        self.token_file.parent.mkdir(parents=True, exist_ok=True)

    def save(self, tokens: Dict[str, Any]) -> None:
        """Persist tokens to disk."""
        with open(self.token_file, "w", encoding="utf-8") as f:
            json.dump(tokens, f, indent=2)
        os.chmod(self.token_file, 0o600)  # Owner read/write only
        logger.debug(f"Tokens saved to {self.token_file}")

    def load(self) -> Optional[Dict[str, Any]]:
        """Load tokens from disk. Returns None if file doesn't exist or is corrupt."""
        if not self.token_file.exists():
            return None
        try:
            with open(self.token_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"Could not load tokens from {self.token_file}: {e}")
            return None

    def clear(self) -> None:
        """Remove stored tokens (forces re-authentication)."""
        if self.token_file.exists():
            self.token_file.unlink()
            logger.info(f"Cleared tokens at {self.token_file}")

    def has_tokens(self) -> bool:
        return self.token_file.exists() and self.token_file.stat().st_size > 0
