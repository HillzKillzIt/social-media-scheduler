"""Centralized logging configuration."""
import logging
import os
from logging.handlers import RotatingFileHandler
from datetime import datetime


def setup_logger(name: str, log_level: str = "INFO", log_dir: str = "./logs") -> logging.Logger:
    """
    Create a logger with both console and rotating file handlers.

    Args:
        name: Logger name (typically __name__ of the calling module)
        log_level: Logging level string (DEBUG, INFO, WARNING, ERROR)
        log_dir: Directory to write log files to

    Returns:
        Configured logger instance
    """
    os.makedirs(log_dir, exist_ok=True)

    level = getattr(logging, log_level.upper(), logging.INFO)
    logger = logging.getLogger(name)
    logger.setLevel(level)

    if logger.handlers:
        return logger  # Already configured

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # Rotating file handler (10 MB per file, keep 5 backups)
    log_file = os.path.join(log_dir, f"scheduler_{datetime.now().strftime('%Y%m')}.log")
    file_handler = RotatingFileHandler(
        log_file, maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger


# Default application logger
app_logger = setup_logger("social_scheduler")
