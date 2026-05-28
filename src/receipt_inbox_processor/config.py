"""
Configuration management for Receipt Inbox Processor.
"""

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional


class Config:
    """Configuration manager for the application."""

    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize configuration.

        Args:
            config_path: Path to the configuration file. If None, uses default location.
        """
        if config_path is None:
            # Default to config/config.json in the project root
            self.config_path = Path(__file__).parent.parent.parent / "config" / "config.json"
        else:
            self.config_path = Path(config_path)

        self._config: Dict[str, Any] = {}
        self.load()

    def load(self) -> None:
        """Load configuration from file."""
        if self.config_path.exists():
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    self._config = json.load(f)
            except (json.JSONDecodeError, IOError) as e:
                print(f"Warning: Could not load config from {self.config_path}: {e}")
                self._config = self._get_defaults()
        else:
            # If config file doesn't exist, create default config
            self._config = self._get_defaults()
            self.save()

    def save(self) -> None:
        """Save current configuration to file."""
        # Ensure the config directory exists
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self._config, f, indent=2, ensure_ascii=False)
        except IOError as e:
            print(f"Error: Could not save config to {self.config_path}: {e}")

    def get(self, key: str, default: Any = None) -> Any:
        """
        Get a configuration value.

        Args:
            key: Dot-separated key path (e.g., 'download_folder')
            default: Default value if key is not found

        Returns:
            The configuration value or default
        """
        keys = key.split('.')
        value = self._config
        try:
            for k in keys:
                value = value[k]
            return value
        except (KeyError, TypeError):
            return default

    def set(self, key: str, value: Any) -> None:
        """
        Set a configuration value.

        Args:
            key: Dot-separated key path (e.g., 'download_folder')
            value: Value to set
        """
        keys = key.split('.')
        config = self._config
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        config[keys[-1]] = value

    def _get_defaults(self) -> Dict[str, Any]:
        """Get default configuration values."""
        return {
            "download_folder": str(Path.home() / "Receipts"),
            "polling_interval_minutes": 5,
            "log_path": str(Path(__file__).parent.parent.parent / "logs" / "app.log"),
            "state_file": str(Path(__file__).parent.parent.parent / "data" / "processed_state.json"),
            "input_source": {
                "type": "mock"
            },
            "mock_input": {
                "enabled": True,
                "subject": "Rimon Market",
                "test_pdfs_folder": r"C:\Users\kfirm\Desktop\tests"
            },
            "gmail": {
                "credentials_file": "credentials.json",
                "token_file": "token.json",
                "query": "is:unread",
                "max_results": 20
            }
        }