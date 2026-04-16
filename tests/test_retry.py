"""Tests for retry decorator."""
import pytest
from unittest.mock import MagicMock
from src.utils.retry import with_retry


def test_retry_succeeds_on_first_attempt():
    mock_fn = MagicMock(return_value="ok")

    @with_retry(max_attempts=3, delay_seconds=0)
    def fn():
        return mock_fn()

    result = fn()
    assert result == "ok"
    assert mock_fn.call_count == 1


def test_retry_retries_on_failure_then_succeeds():
    call_count = {"n": 0}

    @with_retry(max_attempts=3, delay_seconds=0, jitter=False)
    def fn():
        call_count["n"] += 1
        if call_count["n"] < 3:
            raise ConnectionError("temporary error")
        return "success"

    result = fn()
    assert result == "success"
    assert call_count["n"] == 3


def test_retry_raises_after_max_attempts():
    @with_retry(max_attempts=3, delay_seconds=0, jitter=False)
    def fn():
        raise ValueError("always fails")

    with pytest.raises(ValueError, match="always fails"):
        fn()


def test_retry_only_catches_specified_exceptions():
    @with_retry(max_attempts=3, delay_seconds=0, retriable_exceptions=(ConnectionError,))
    def fn():
        raise TypeError("not retriable")

    with pytest.raises(TypeError):
        fn()
