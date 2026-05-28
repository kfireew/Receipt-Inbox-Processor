"""
File processing utilities for saving and organizing PDF receipts.
"""

import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import List, Optional
import unicodedata


class FileProcessor:
    """Handles saving and organizing PDF files."""

    def __init__(self, download_folder: str):
        """
        Initialize file processor.

        Args:
            download_folder: Base folder where files will be saved
        """
        self.download_folder = Path(download_folder)
        # Ensure download folder exists
        self.download_folder.mkdir(parents=True, exist_ok=True)

    def sanitize_filename(self, filename: str) -> str:
        """
        Sanitize a string for use as a filename or folder name.
        Removes or replaces invalid characters for Windows filesystem.

        Args:
            filename: Original string to sanitize

        Returns:
            Sanitized string safe for filenames
        """
        # Remove or replace invalid Windows filename characters: < > : " | ? * \ /
        # Also remove control characters and normalize unicode
        filename = unicodedata.normalize('NFKD', filename)

        # Replace invalid characters with underscore
        invalid_chars = r'<>:"/\|?*\x00-\x1f'
        for char in invalid_chars:
            filename = filename.replace(char, '_')

        # Remove leading/trailing spaces and dots (Windows doesn't like these)
        filename = filename.strip(' .')

        # Ensure filename is not empty
        if not filename:
            filename = "unnamed"

        return filename

    def create_store_folder(self, store_name: str, date: Optional[datetime] = None) -> Path:
        """
        Create a folder for a specific store and date.

        Args:
            store_name: Name of the store/vendor
            date: Date for the folder (defaults to now)

        Returns:
            Path to the created folder
        """
        if date is None:
            date = datetime.now()

        # Sanitize store name for folder name
        sanitized_store = self.sanitize_filename(store_name)

        # Create date subfolder in YYYY-MM-DD format
        date_folder = date.strftime("%Y-%m-%d")

        # Create full path: download_folder/store_name/date/
        target_folder = self.download_folder / sanitized_store / date_folder
        target_folder.mkdir(parents=True, exist_ok=True)

        return target_folder

    def save_pdf(self, source_path: Path, destination_folder: Path,
                 custom_filename: Optional[str] = None) -> Optional[Path]:
        """
        Save a PDF file to the destination folder.

        Args:
            source_path: Path to the source PDF file
            destination_folder: Folder where the PDF should be saved
            custom_filename: Optional custom filename (without extension)

        Returns:
            Path to the saved file, or None if failed
        """
        try:
            # Validate source file exists
            if not source_path.exists() or not source_path.is_file():
                print(f"Error: Source file does not exist: {source_path}")
                return None

            # Validate it's a PDF (by extension)
            if source_path.suffix.lower() != '.pdf':
                print(f"Warning: Source file is not a PDF: {source_path}")

            # Determine filename
            if custom_filename:
                # Sanitize custom filename and ensure .pdf extension
                filename = self.sanitize_filename(custom_filename)
                if not filename.lower().endswith('.pdf'):
                    filename += '.pdf'
            else:
                # Use original filename
                filename = source_path.name

            # Create destination path
            dest_path = destination_folder / filename

            # Handle filename conflicts by adding a counter
            counter = 1
            original_dest_path = dest_path
            while dest_path.exists():
                stem = original_dest_path.stem
                suffix = original_dest_path.suffix
                dest_path = destination_folder / f"{stem}_{counter}{suffix}"
                counter += 1
                # Prevent infinite loop
                if counter > 100:
                    print(f"Error: Too many filename conflicts for {source_path}")
                    return None

            # Copy the file
            shutil.copy2(source_path, dest_path)
            return dest_path

        except Exception as e:
            print(f"Error saving PDF {source_path}: {e}")
            return None

    def process_item_files(self, item_subject: str, file_paths: List[str],
                          store_name: Optional[str] = None) -> List[str]:
        """
        Process all files for an item, saving them to organized folders.

        Args:
            item_subject: Subject/title of the item (used for store name if not provided)
            file_paths: List of file paths to process
            store_name: Optional store name (defaults to item_subject if not provided)

        Returns:
            List of successfully saved file paths
        """
        if store_name is None:
            store_name = item_subject

        # Use current date for folder organization
        date = datetime.now()
        destination_folder = self.create_store_folder(store_name, date)

        saved_files = []
        for file_path in file_paths:
            source_path = Path(file_path)
            saved_path = self.save_pdf(source_path, destination_folder)
            if saved_path:
                saved_files.append(str(saved_path.absolute()))
            else:
                print(f"Failed to save file: {file_path}")

        return saved_files