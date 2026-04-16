"""Retry decorator with exponential backoff and jitter."""
import time
import functools
import random
from typing import Callable, Tuple, Type

from src.utils.logger import setup_logger

logger = setup_logger(__name__)


def with_retry(
    max_attempts: int = 3,
    delay_seconds: float = 30.0,
    backoff_factor: float = 2.0,
    jitter: bool = True,
    retriable_exceptions: Tuple[Type[Exception], ...] = (Exception,),
):
    """
    Decorator that retries a function on failure with exponential backoff.

    Args:
        max_attempts: Total number of attempts (including the first)
        delay_seconds: Initial delay between retries in seconds
        backoff_factor: Multiplier applied to delay after each failure
        jitter: Add random jitter (±20%) to avoid thundering-herd problems
        retriable_exceptions: Tuple of exception types that should trigger a retry

    Usage:
        @with_retry(max_attempts=3, delay_seconds=30)
        def upload_video(...):
            ...
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            current_delay = delay_seconds
            last_exception = None

            for attempt in range(1, max_attempts + 1):
                try:
                    result = func(*args, **kwargs)
                    if attempt > 1:
                        logger.info(f"[{func.__name__}] Succeeded on attempt {attempt}/{max_attempts}")
                    return result

                except retriable_exceptions as exc:
                    last_exception = exc
                    if attempt == max_attempts:
                        logger.error(
                            f"[{func.__name__}] Failed after {max_attempts} attempts. "
                            f"Last error: {exc}"
                        )
                        raise

                    sleep_time = current_delay
                    if jitter:
                        sleep_time *= random.uniform(0.8, 1.2)

                    logger.warning(
                        f"[{func.__name__}] Attempt {attempt}/{max_attempts} failed: {exc}. "
                        f"Retrying in {sleep_time:.1f}s..."
                    )
                    time.sleep(sleep_time)
                    current_delay *= backoff_factor

            raise last_exception  # Should not reach here

        return wrapper
    return decorator
