"""
Unit tests for FileProcessor class.
"""

import os
import tempfile
from datetime import datetime
from pathlib import Path
import pytest
import shutil

from src.receipt_inbox_processor.file_processor import FileProcessor


def test_file_processor_initialization():
    """Test FileProcessor initialization."""
    with tempfile.TemporaryDirectory() as temp_dir:
        download_folder = Path(temp_dir) / "downloads"
        processor = FileProcessor(str(download_folder))

        assert processor.download_folder == download_folder
        assert download_folder.exists()  # Should be created automatically


def test_sanitize_filename():
    """Test filename sanitization."""
    processor = FileProcessor(".")

    # Test invalid Windows characters
    assert processor.sanitize_filename('test<>:"/\\|?*name') == 'test__________name'

    # Test control characters
    assert processor.sanitize_filename('test\x00\x01\x02name') == 'test___name'

    # Test leading/trailing spaces and dots
    assert processor.sanitize_filename('  .test...  ') == 'test'

    # Test empty string
    assert processor.sanitize_filename('') == 'unnamed'

    # Test normal string
    assert processor.sanitize_filename('normal_name') == 'normal_name'

    # Test unicode normalization
    assert processor.sanitize_filename('café') == 'café'


def test_create_store_folder():
    """Test creating store folders."""
    with tempfile.TemporaryDirectory() as temp_dir:
        download_folder = Path(temp_dir) / "downloads"
        processor = FileProcessor(str(download_folder))

        # Test basic folder creation
        store_folder = processor.create_store_folder("Test Store")
        expected = download_folder / "Test Store" / datetime.now().strftime("%Y-%m-%d")
        assert store_folder == expected
        assert store_folder.exists()

        # Test with specific date
        test_date = datetime(2026, 5, 14)
        store_folder_dated = processor.create_store_folder("Test Store", test_date)
        expected_dated = download_folder / "Test Store" / "2026-05-14"
        assert store_folder_dated == expected_dated
        assert store_folder_dated.exists()

        # Test sanitization of store name
        store_folder_sanitized = processor.create_store_folder('Test<>:"/\\|?*Store')
        expected_sanitized = download_folder / "Test__________Store" / datetime.now().strftime("%Y-%m-%d")
        assert store_folder_sanitized == expected_sanitized
        assert store_folder_sanitized.exists()


def test_save_pdf():
    """Test saving PDF files."""
    with tempfile.TemporaryDirectory() as temp_dir:
        download_folder = Path(temp_dir) / "downloads"
        processor = FileProcessor(str(download_folder))

        # Create a test PDF file
        source_file = Path(temp_dir) / "test.pdf"
        source_file.write_bytes(b"%PDF-1.4\ntest pdf content")

        # Create destination folder
        dest_folder = Path(temp_dir) / "destination"
        dest_folder.mkdir()

        # Save the PDF
        saved_path = processor.save_pdf(source_file, dest_folder)

        assert saved_path is not None
        assert saved_path.exists()
        assert saved_path.name == "test.pdf"
        assert saved_path.read_bytes() == source_file.read_bytes()

        # Test with custom filename
        saved_path_custom = processor.save_pdf(source_file, dest_folder, "custom_name")
        assert saved_path_custom is not None
        assert saved_path_custom.name == "custom_name.pdf"

        # Test filename conflict handling
        # Create existing file
        existing_file = dest_folder / "test.pdf"
        existing_file.write_bytes(b"existing content")

        saved_path_conflict = processor.save_pdf(source_file, dest_folder)
        assert saved_path_conflict is not None
        assert saved_path_conflict.name == "test_1.pdf"  # Should get _1 suffix
        assert saved_path_conflict.read_bytes() == source_file.read_bytes()


def test_save_pdf_invalid_source():
    """Test saving PDF with invalid source."""
    with tempfile.TemporaryDirectory() as temp_dir:
        download_folder = Path(temp_dir) / "downloads"
        processor = FileProcessor(str(download_folder))

        dest_folder = Path(temp_dir) / "destination"
        dest_folder.mkdir()

        # Test non-existent file
        result = processor.save_pdf(Path(temp_dir) / "nonexistent.pdf", dest_folder)
        assert result is None

        # Test directory instead of file
        result = processor.save_pdf(Path(temp_dir), dest_folder)
        assert result is None

        # Test non-PDF file (by extension) - should still work but warn
        text_file = Path(temp_dir) / "test.txt"
        text_file.write_text("not a pdf")
        result = processor.save_pdf(text_file, dest_folder)
        # Should still save it (we don't enforce PDF content validation)
        assert result is not None
        assert result.exists()


def test_process_item_files():
    """Test processing multiple files for an item."""
    with tempfile.TemporaryDirectory() as temp_dir:
        download_folder = Path(temp_dir) / "downloads"
        processor = FileProcessor(str(download_folder))

        # Create test PDF files
        file1 = Path(temp_dir) / "receipt1.pdf"
        file1.write_bytes(b"%PDF-1.4\nreceipt 1")

        file2 = Path(temp_dir) / "receipt2.pdf"
        file2.write_bytes(b"%PDF-1.4\nreceipt 2")

        # Process files
        saved_paths = processor.process_item_files(
            item_subject="Test Store",
            file_paths=[str(file1), str(file2)]
        )

        assert len(saved_paths) == 2
        for path_str in saved_paths:
            path = Path(path_str)
            assert path.exists()
            assert path.is_file()
            # Should be in Test Store folder with today's date
            date_folder = datetime.now().strftime("%Y-%m-%d")
            assert f"Test Store{os.sep}{date_folder}" in path_str

        # Test with custom store name
        saved_paths_custom = processor.process_item_files(
            item_subject="Test Subject",
            file_paths=[str(file1)],
            store_name="Custom Store"
        )

        assert len(saved_paths_custom) == 1
        path = Path(saved_paths_custom[0])
        date_folder = datetime.now().strftime("%Y-%m-%d")
        assert f"Custom Store{os.sep}{date_folder}" in str(path)


def test_process_item_files_missing():
    """Test processing files when some are missing."""
    with tempfile.TemporaryDirectory() as temp_dir:
        download_folder = Path(temp_dir) / "downloads"
        processor = FileProcessor(str(download_folder))

        # Create one valid PDF file
        file1 = Path(temp_dir) / "valid.pdf"
        file1.write_bytes(b"%PDF-1.4\nvalid")

        # Process with one valid and one missing file
        saved_paths = processor.process_item_files(
            item_subject="Test Store",
            file_paths=[str(file1), str(Path(temp_dir) / "missing.pdf")]
        )

        # Should only save the valid file
        assert len(saved_paths) == 1
        assert Path(saved_paths[0]).name == "valid.pdf"