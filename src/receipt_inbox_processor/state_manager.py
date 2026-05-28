"""
State management for tracking processed items using JSON files.
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set
import hashlib


class ProcessedItem:
    """Represents a processed item."""

    def __init__(
        self,
        item_id: str,
        subject: str,
        store_name: str,
        processed_at: datetime,
        file_paths: List[str],
        source_type: str = "mock"
    ):
        self.item_id = item_id
        self.subject = subject
        self.store_name = store_name
        self.processed_at = processed_at.isoformat()
        self.file_paths = file_paths
        self.source_type = source_type

    def to_dict(self) -> Dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "item_id": self.item_id,
            "subject": self.subject,
            "store_name": self.store_name,
            "processed_at": self.processed_at,
            "file_paths": self.file_paths,
            "source_type": self.source_type
        }

    @classmethod
    def from_dict(cls, data: Dict) -> 'ProcessedItem':
        """Create from dictionary."""
        item = cls(
            item_id=data["item_id"],
            subject=data["subject"],
            store_name=data["store_name"],
            processed_at=datetime.fromisoformat(data["processed_at"]),
            file_paths=data["file_paths"],
            source_type=data.get("source_type", "mock")
        )
        return item


class StateManager:
    """Manages the processed state using JSON files."""

    def __init__(self, state_file_path: str):
        """
        Initialize state manager.

        Args:
            state_file_path: Path to the JSON state file
        """
        self.state_file = Path(state_file_path)
        self.processed_items: Dict[str, ProcessedItem] = {}
        self._load_state()

    def _load_state(self) -> None:
        """Load state from JSON file."""
        if self.state_file.exists():
            try:
                with open(self.state_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for item_id, item_data in data.items():
                        self.processed_items[item_id] = ProcessedItem.from_dict(item_data)
            except (json.JSONDecodeError, IOError, KeyError) as e:
                print(f"Warning: Could not load state from {self.state_file}: {e}")
                self.processed_items = {}
        else:
            # Ensure directory exists
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            self.processed_items = {}

    def _save_state(self) -> None:
        """Save state to JSON file."""
        try:
            # Ensure directory exists
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            data = {
                item_id: item.to_dict()
                for item_id, item in self.processed_items.items()
            }
            with open(self.state_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except IOError as e:
            print(f"Error: Could not save state to {self.state_file}: {e}")

    def is_processed(self, item_id: str) -> bool:
        """
        Check if an item has been processed.

        Args:
            item_id: Unique identifier for the item

        Returns:
            True if item has been processed, False otherwise
        """
        return item_id in self.processed_items

    def add_processed_item(self, item: ProcessedItem) -> None:
        """
        Add a processed item to the state.

        Args:
            item: ProcessedItem to add
        """
        self.processed_items[item.item_id] = item
        self._save_state()

    def get_processed_items(self) -> List[ProcessedItem]:
        """
        Get all processed items.

        Returns:
            List of all processed items
        """
        return list(self.processed_items.values())

    def clear_state(self) -> None:
        """Clear all processed items."""
        self.processed_items = {}
        self._save_state()

    @staticmethod
    def generate_item_id(subject: str, file_paths: List[str]) -> str:
        """
        Generate a unique ID for an item based on subject and file paths.

        Args:
            subject: Email subject/title
            file_paths: List of file paths associated with the item

        Returns:
            Unique identifier string
        """
        # Create a hash of subject and sorted file paths
        content = subject + "".join(sorted(file_paths))
        return hashlib.md5(content.encode('utf-8')).hexdigest()[:16]