"""Tests for config loader."""
import os
import tempfile
import pytest
import yaml
from src.utils.config import load_config


def test_load_valid_yaml(tmp_path):
    cfg_file = tmp_path / "test.yaml"
    cfg_file.write_text(yaml.dump({"key": "value", "nested": {"a": 1}}))
    result = load_config(str(cfg_file))
    assert result["key"] == "value"
    assert result["nested"]["a"] == 1


def test_env_var_substitution(tmp_path, monkeypatch):
    monkeypatch.setenv("MY_SECRET", "hello")
    cfg_file = tmp_path / "test.yaml"
    cfg_file.write_text("token: ${MY_SECRET}")
    result = load_config(str(cfg_file))
    assert result["token"] == "hello"


def test_missing_env_var_kept_as_placeholder(tmp_path):
    cfg_file = tmp_path / "test.yaml"
    cfg_file.write_text("token: ${UNDEFINED_VAR_XYZ}")
    result = load_config(str(cfg_file))
    assert result["token"] == "${UNDEFINED_VAR_XYZ}"


def test_file_not_found():
    with pytest.raises(FileNotFoundError):
        load_config("/nonexistent/path/config.yaml")
