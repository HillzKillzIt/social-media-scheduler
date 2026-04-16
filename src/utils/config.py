"""Configuration loader — reads YAML files and resolves environment variable placeholders."""
import os
import re
import yaml
from pathlib import Path
from typing import Any, Dict, Optional


def _resolve_env_vars(value: Any) -> Any:
    """Recursively replace ${VAR} placeholders with environment variable values."""
    if isinstance(value, str):
        pattern = re.compile(r"\$\{([^}]+)\}")
        def replacer(match):
            env_key = match.group(1)
            return os.environ.get(env_key, match.group(0))  # Keep placeholder if not set
        return pattern.sub(replacer, value)
    elif isinstance(value, dict):
        return {k: _resolve_env_vars(v) for k, v in value.items()}
    elif isinstance(value, list):
        return [_resolve_env_vars(item) for item in value]
    return value


def load_config(config_path: str) -> Dict[str, Any]:
    """
    Load and parse a YAML config file, resolving environment variable references.

    Args:
        config_path: Path to the YAML file

    Returns:
        Parsed configuration dictionary

    Raises:
        FileNotFoundError: If the config file does not exist
        yaml.YAMLError: If the YAML is malformed
    """
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with open(path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f)

    return _resolve_env_vars(raw or {})


def load_platform_config(config_dir: str = "./config") -> Dict[str, Any]:
    """Load platforms.yaml from the config directory."""
    return load_config(os.path.join(config_dir, "platforms.yaml"))


def load_schedule_config(config_dir: str = "./config") -> Dict[str, Any]:
    """Load schedule.yaml from the config directory."""
    return load_config(os.path.join(config_dir, "schedule.yaml"))
