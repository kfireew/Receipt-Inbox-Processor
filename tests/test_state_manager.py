"""
Unit tests for StateManager class.
"""

import json
import tempfile
from datetime import datetime
from pathlib import Path
import pytest

from src.receipt_inbox_processor.state_manager import StateManager, ProcessedItem


def test_processed_item_creation():
    """Test creating a ProcessedItem."""
    item_id = "test123"
    subject = "Test Subject"
    store_name = "Test Store"
    processed_at = datetime(2026, 5, 14, 10, 30, 0)
    file_paths = ["C:\\test\\file1.pdf", "C:\\test\\file2.pdf"]
    source_type = "mock"

    item = ProcessedItem(
        item_id=item_id,
        subject=subject,
        store_name=store_name,
        processed_at=processed_at,
        file_paths=file_paths,
        source_type=source_type
    )

    assert item.item_id == item_id
    assert item.subject == subject
    assert item.store_name == store_name
    assert item.processed_at == processed_at.isoformat()
    assert item.file_paths == file_paths
    assert item.source_type == source_type


def test_processed_item_serialization():
    """Test converting ProcessedItem to dict and back."""
    original_item = ProcessedItem(
        item_id="test123",
        subject="Test Subject",
        store_name="Test Store",
        processed_at=datetime(2026, 5, 14, 10, 30, 0),
        file_paths=["C:\\test\\file1.pdf"],
        source_type="mock"
    )

    # Convert to dict
    item_dict = original_item.to_dict()
    assert isinstance(item_dict, dict)
    assert item_dict["item_id"] == "test123"
    assert item_dict["subject"] == "Test Subject"
    assert item_dict["store_name"] == "Test Store"
    assert item_dict["processed_at"] == "2026-05-14T10:30:00"
    assert item_dict["file_paths"] == ["C:\\test\\file1.pdf"]
    assert item_dict["source_type"] == "mock"

    # Create from dict
    restored_item = ProcessedItem.from_dict(item_dict)
    assert restored_item.item_id == original_item.item_id
    assert restored_item.subject == original_item.subject
    assert restored_item.store_name == original_item.store_name
    assert restored_item.processed_at == original_item.processed_at
    assert restored_item.file_paths == original_item.file_paths
    assert restored_item.source_type == original_item.source_type


def test_state_manager_initialization():
    """Test StateManager initialization with empty state."""
    with tempfile.TemporaryDirectory() as temp_dir:
        state_file = Path(temp_dir) / "test_state.json"
        state_manager = StateManager(str(state_file))

        assert state_manager.state_file == state_file
        assert len(state_manager.processed_items) == 0
        assert state_file.exists()  # Should create empty state file


def test_state_manager_load_existing():
    """Test StateManager loading existing state."""
    with tempfile.TemporaryDirectory() as temp_dir:
        state_file = Path(temp_dir) / "test_state.json"

        # Create initial state data
        initial_data = {
            "item1": {
                "item_id": "item1",
                "subject": "Test Subject 1",
                "store_name": "Test Store 1",
                "processed_at": "2026-05-14T10:30:00",
                "file_paths": ["C:\\test\\file1.pdf"],
                "source_type": "mock"
            }
        }

        with open(state_file, 'w') as f:
            json.dump(initial_data, f)

        # Load state
        state_manager = StateManager(str(state_file))

        assert len(state_manager.processed_items) == 1
        assert "item1" in state_manager.processed_items
        item = state_manager.processed_items["item1"]
        assert item.item_id == "item1"
        assert item.subject == "Test Subject 1"
        assert item.store_name == "Test Store 1"


def test_state_manager_is_processed():
    """Test checking if item is processed."""
    with tempfile.TemporaryDirectory() as temp_dir:
        state_file = Path(temp_dir) / "test_state.json"
        state_manager = StateManager(str(state_file))

        # Initially nothing processed
        assert not state_manager.is_processed("new_item")

        # Add an item
        item = ProcessedItem(
            item_id="test_item",
            subject="Test Subject",
            store_name="Test Store",
            processed_at=datetime.now(),
            file_paths=["C:\\test\\file.pdf"]
        )
        state_manager.add_processed_item(item)

        # Now it should be processed
        assert state_manager.is_processed("test_item")
        assert not state_manager.is_processed("different_item")


def test_state_manager_add_and_get_items():
    """Test adding and retrieving processed items."""
    with tempfile.TemporaryDirectory() as temp_dir:
        state_file = Path(temp_dir) / "test_state.json"
        state_manager = StateManager(str(state_file))

        # Add multiple items
        item1 = ProcessedItem(
            item_id="item1",
            subject="Subject 1",
            store_name="Store 1",
            processed_at=datetime(2026, 5, 14, 10, 0, 0),
            file_paths=["C:\\test\\file1.pdf"]
        )

        item2 = ProcessedItem(
            item_id="item2",
            subject="Subject 2",
            store_name="Store 2",
            processed_at=datetime(2026, 5, 14, 11, 0, 0),
            file_paths=["C:\\test\\file2.pdf", "C:\\test\\file3.pdf"]
        )

        state_manager.add_processed_item(item1)
        state_manager.add_processed_item(item2)

        # Check count
        items = state_manager.get_processed_items()
        assert len(items) == 2

        # Check items
        item_ids = {item.item_id for item in items}
        assert item_ids == {"item1", "item2"}

        # Check specific item
        found_item1 = next((item for item in items if item.item_id == "item1"), None)
        assert found_item1 is not None
        assert found_item1.subject == "Subject 1"
        assert found_item1.file_paths == ["C:\\test\\file1.pdf"]


def test_state_manager_duplicate_prevention():
    """Test that adding the same item twice doesn't create duplicates."""
    with tempfile.TemporaryDirectory() as temp_dir:
        state_file = Path(temp_dir) / "test_state.json"
        state_manager = StateManager(str(state_file))

        item = ProcessedItem(
            item_id="duplicate_test",
            subject="Test Subject",
            store_name="Test Store",
            processed_at=datetime(2026, 5, 14, 10, 0, 0),
            file_paths=["C:\\test\\file.pdf"]
        )

        # Add item twice
        state_manager.add_processed_item(item)
        state_manager.add_processed_item(item)  # Should not create duplicate

        items = state_manager.get_processed_items()
        assert len(items) == 1
        assert items[0].item_id == "duplicate_test"


def test_state_manager_clear():
    """Test clearing all processed items."""
    with tempfile.TemporaryDirectory() as temp_dir:
        state_file = Path(temp_dir) / "test_state.json"
        state_manager = StateManager(str(state_file))

        # Add some items
        item1 = ProcessedItem(
            item_id="item1",
            subject="Subject 1",
            store_name="Store 1",
            processed_at=datetime.now(),
            file_paths=["C:\\test\\file1.pdf"]
        )

        item2 = ProcessedItem(
            item_id="item2",
            subject="Subject 2",
            store_name="Store 2",
            processed_at=datetime.now(),
            file_paths=["C:\\test\\file2.pdf"]
        )

        state_manager.add_processed_item(item1)
        state_manager.add_processed_item(item2)

        assert len(state_manager.get_processed_items()) == 2

        # Clear state
        state_manager.clear_state()

        assert len(state_manager.get_processed_items()) == 0
        assert not state_manager.is_processed("item1")
        assert not state_manager.is_processed("item2")


def test_generate_item_id():
    """Test generating unique item IDs."""
    subject = "Test Subject"
    file_paths = ["C:\\test\\file1.pdf", "C:\\test\\file2.pdf"]

    id1 = StateManager.generate_item_id(subject, file_paths)
    id2 = StateManager.generate_item_id(subject, file_paths)

    # Same inputs should produce same ID
    assert id1 == id2
    assert len(id1) == 16  # MD5 hash truncated to 16 chars

    # Different subjects should produce different IDs
    id3 = StateManager.generate_item_id("Different Subject", file_paths)
    assert id1 != id3

    # Different file orders should produce same ID (sorted)
    id4 = StateManager.generate_item_id(subject, ["C:\\test\\file2.pdf", "C:\\test\\file1.pdf"])
    assert id1 == id4


def test_state_manager_corrupted_file_handling():
    """Test handling of corrupted state file."""
    with tempfile.TemporaryDirectory() as temp_dir:
        state_file = Path(temp_dir) / "test_state.json"

        # Create corrupted JSON file
        with open(state_file, 'w') as f:
            f.write('{"invalid": json}')

        # Should handle gracefully and start with empty state
        state_manager = StateManager(str(state_file))
        assert len(state_manager.processed_items) == 0

        # Should be able to add new items
        item = ProcessedItem(
            item_id="new_item",
            subject="New Subject",
            store_name="New Store",
            processed_at=datetime.now(),
            file_paths=["C:\\test\\file.pdf"]
        )
        state_manager.add_processed_item(item)
        assert len(state_manager.get_processed_items()) == 1