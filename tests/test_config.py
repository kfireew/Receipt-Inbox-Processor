"""
Unit tests for Config class.
"""

import json
import os
import tempfile
from pathlib import Path
import pytest

from src.receipt_inbox_processor.config import Config


def test_config_defaults():
    """Test that config loads with default values when no file exists."""
    with tempfile.TemporaryDirectory() as temp_dir:
        config_path = Path(temp_dir) / "nonexistent.json"
        config = Config(str(config_path))

        # Check default values
        assert config.get("polling_interval_minutes") == 5
        assert config.get("mock_input.enabled") == True
        assert config.get("mock_input.subject") == "Rimon Market"
        assert config.get("input_source.type") == "mock"


def test_config_load_from_file():
    """Test loading configuration from file."""
    with tempfile.TemporaryDirectory() as temp_dir:
        config_path = Path(temp_dir) / "test_config.json"

        # Create test config
        test_config = {
            "download_folder": "C:\\test\\receipts",
            "polling_interval_minutes": 10,
            "mock_input": {
                "subject": "Test Market",
                "test_pdfs_folder": "C:\\test\\pdfs"
            }
        }

        with open(config_path, 'w') as f:
            json.dump(test_config, f)

        # Load config
        config = Config(str(config_path))

        # Check values
        assert config.get("download_folder") == "C:\\test\\receipts"
        assert config.get("polling_interval_minutes") == 10
        assert config.get("mock_input.subject") == "Test Market"
        assert config.get("mock_input.test_pdfs_folder") == "C:\\test\\pdfs"


def test_config_get_with_default():
    """Test getting config values with default fallback."""
    with tempfile.TemporaryDirectory() as temp_dir:
        config_path = Path(temp_dir) / "test_config.json"
        config = Config(str(config_path))

        # Get existing value
        assert config.get("polling_interval_minutes", 0) == 5  # default

        # Get non-existing value with default
        assert config.get("nonexistent.key", "default") == "default"

        # Get non-existing value without default
        assert config.get("nonexistent.key") is None


def test_config_set_and_get():
    """Test setting and getting config values."""
    with tempfile.TemporaryDirectory() as temp_dir:
        config_path = Path(temp_dir) / "test_config.json"
        config = Config(str(config_path))

        # Set a value
        config.set("test.key", "test_value")

        # Get the value
        assert config.get("test.key") == "test_value"

        # Set nested value
        config.set("nested.deep.key", "deep_value")
        assert config.get("nested.deep.key") == "deep_value"


def test_config_save_and_reload():
    """Test saving config and reloading it."""
    with tempfile.TemporaryDirectory() as temp_dir:
        config_path = Path(temp_dir) / "test_config.json"
        config = Config(str(config_path))

        # Modify config
        config.set("download_folder", "C:\\modified\\path")
        config.set("polling_interval_minutes", 15)

        # Save config
        config.save()

        # Reload config
        config2 = Config(str(config_path))

        # Check values persisted
        assert config2.get("download_folder") == "C:\\modified\\path"
        assert config2.get("polling_interval_minutes") == 15


def test_config_expand_vars():
    """Test that environment variables are handled in paths."""
    with tempfile.TemporaryDirectory() as temp_dir:
        config_path = Path(temp_dir) / "test_config.json"

        # Create config with placeholder
        test_config = {
            "download_folder": "%USERPROFILE%\\Receipts",
            "log_path": "%~dp0logs\\app.log"
        }

        with open(config_path, 'w') as f:
            json.dump(test_config, f)

        config = Config(str(config_path))

        # Note: Actual expansion would happen in usage, not in Config class
        # The Config class just stores the raw values
        assert config.get("download_folder") == "%USERPROFILE%\\Receipts"
        assert config.get("log_path") == "%~dp0logs\\app.log"