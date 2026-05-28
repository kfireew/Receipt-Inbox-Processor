"""
Email state management for tracking PDFs fetched from and processed via email.
"""

import json
from pathlib import Path
from typing import Set
import logging


class EmailStateManager:
    """Manages state for PDFs fetched from email and processed via GUI."""

    def __init__(self, state_file: Path):
        """
        Initialize email state manager.

        Args:
            state_file: Path to the JSON state file
        """
        self.state_file = state_file
        self.fetched_pdfs: Set[str] = set()    # PDFs fetched from email
        self.processed_pdfs: Set[str] = set()  # PDFs processed by GUI
        self.logger = logging.getLogger(__name__)
        self._load_state()

    def _load_state(self) -> None:
        """Load state from JSON file."""
        if self.state_file.exists():
            try:
                with open(self.state_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.fetched_pdfs = set(data.get('fetched_pdfs', []))
                    self.processed_pdfs = set(data.get('processed_pdfs', []))
                self.logger.debug(f"Loaded email state: {len(self.fetched_pdfs)} fetched, {len(self.processed_pdfs)} processed")
            except (json.JSONDecodeError, IOError, KeyError) as e:
                self.logger.warning(f"Could not load email state from {self.state_file}: {e}")
                self.fetched_pdfs = set()
                self.processed_pdfs = set()
        else:
            # Ensure directory exists
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            self.logger.debug("No existing email state file, starting fresh")

    def _save_state(self) -> None:
        """Save state to JSON file."""
        try:
            # Ensure directory exists
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            data = {
                'fetched_pdfs': list(self.fetched_pdfs),
                'processed_pdfs': list(self.processed_pdfs)
            }
            with open(self.state_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            self.logger.debug(f"Saved email state: {len(self.fetched_pdfs)} fetched, {len(self.processed_pdfs)} processed")
        except IOError as e:
            self.logger.error(f"Could not save email state to {self.state_file}: {e}")

    def is_fetched(self, pdf_path: str) -> bool:
        """
        Check if a PDF has been fetched from email.

        Args:
            pdf_path: Path to the PDF file

        Returns:
            True if PDF has been fetched, False otherwise
        """
        return pdf_path in self.fetched_pdfs

    def is_processed(self, pdf_path: str) -> bool:
        """
        Check if a PDF has been processed via GUI.

        Args:
            pdf_path: Path to the PDF file

        Returns:
            True if PDF has been processed, False otherwise
        """
        return pdf_path in self.processed_pdfs

    def mark_fetched(self, pdf_path: str) -> None:
        """
        Mark a PDF as fetched from email.

        Args:
            pdf_path: Path to the PDF file
        """
        self.fetched_pdfs.add(pdf_path)
        self._save_state()

    def mark_processed(self, pdf_path: str) -> None:
        """
        Mark a PDF as processed via GUI.

        Args:
            pdf_path: Path to the PDF file
        """
        self.processed_pdfs.add(pdf_path)
        self._save_state()

    def get_unprocessed(self) -> Set[str]:
        """
        Get PDFs that have been fetched but not yet processed.

        Returns:
            Set of PDF paths that are fetched but not processed
        """
        return self.fetched_pdfs - self.processed_pdfs

    def get_fetched_count(self) -> int:
        """Get count of fetched PDFs."""
        return len(self.fetched_pdfs)

    def get_processed_count(self) -> int:
        """Get count of processed PDFs."""
        return len(self.processed_pdfs)

    def get_unprocessed_count(self) -> int:
        """Get count of unprocessed (fetched but not processed) PDFs."""
        return len(self.get_unprocessed())

    def clear_state(self) -> None:
        """Clear all state."""
        self.fetched_pdfs.clear()
        self.processed_pdfs.clear()
        self._save_state()