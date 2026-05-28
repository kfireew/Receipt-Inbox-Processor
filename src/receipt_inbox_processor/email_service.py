"""
Email processing service for fetching and managing email-derived PDFs.
"""

import os
import time
import signal
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Callable
import logging

from .config import Config
from .state_manager import StateManager
from .file_input import InputSource, create_input_source
from .file_processor import FileProcessor
from .email_state import EmailStateManager


class EmailProcessingService:
    """Service for processing email-derived PDFs."""

    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize email processing service.

        Args:
            config_path: Optional path to configuration file
        """
        self.config = Config(config_path)
        self.state_manager = StateManager(
            self.config.get("state_file")
        )
        self.file_processor = FileProcessor(
            self.config.get("download_folder")
        )
        self.email_state = EmailStateManager(
            Path(self.config.get("download_folder")) / "email_state.json"
        )
        self.input_source: InputSource = create_input_source(self.config)
        self.running = False
        self._new_pdfs_callback: Optional[Callable[[int], None]] = None
        self._setup_logging()
        self._setup_signal_handlers()

    def _setup_logging(self) -> None:
        """Setup logging configuration."""
        log_path = Path(self.config.get("log_path"))
        log_path.parent.mkdir(parents=True, exist_ok=True)

        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_path, encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)

    def _setup_signal_handlers(self) -> None:
        """Setup signal handlers for graceful shutdown."""
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

    def set_new_pdfs_callback(self, callback: Optional[Callable[[int, List[str]], None]]) -> None:
        """
        Set a callback to be invoked when new PDFs are fetched.

        Args:
            callback: Function that takes an integer count of new PDFs and a list of the new PDF paths.
        """
        self._new_pdfs_callback = callback

    def _signal_handler(self, signum, frame) -> None:
        """Handle shutdown signals gracefully."""
        self.logger.info(f"Received signal {signum}, shutting down gracefully...")
        self.running = False

    def fetch_and_save_email_pdfs(self) -> int:
        """
        Fetch emails and save PDFs to email-specific folder.

        Returns:
            Number of new PDFs fetched and saved
        """
        self.logger.info("Fetching emails...")
        try:
            items = self.input_source.fetch_items()
            self.logger.info(f"Fetched {len(items)} items from {self.input_source.get_source_type()} source")

            # Track which PDFs were newly fetched in this run
            newly_fetched_paths: List[str] = []

            for item in items:
                try:
                    # Extract item data
                    subject = item.get("subject", "Unknown")
                    file_paths = item.get("file_paths", [])
                    item_id = item.get("item_id")
                    timestamp_str = item.get("timestamp")
                    source_type = item.get("source_type", self.input_source.get_source_type())

                    # Validate required fields
                    if not subject or not file_paths:
                        self.logger.warning(f"Skipping item with missing subject or file paths: {item}")
                        continue

                    # Generate item ID if not provided
                    if not item_id:
                        from .state_manager import StateManager
                        item_id = StateManager.generate_item_id(subject, file_paths)

                    # Check if already processed (using main state manager for deduplication)
                    if self.state_manager.is_processed(item_id):
                        self.logger.info(f"Skipping already processed item: {item_id} ({subject})")
                        continue

                    # Parse timestamp if provided
                    processed_at = datetime.now()
                    if timestamp_str:
                        try:
                            processed_at = datetime.fromisoformat(timestamp_str)
                        except ValueError:
                            self.logger.warning(f"Invalid timestamp format: {timestamp_str}, using current time")

                    # Determine store name (use subject for email-fetched items)
                    store_name = f"Email_{subject}"

                    self.logger.info(f"Processing email item: {item_id} - {subject} ({len(file_paths)} files)")

                    # Save files to email-specific folder
                    saved_file_paths = self._save_to_email_folder(
                        item_subject=subject,
                        file_paths=file_paths,
                        store_name=store_name
                    )

                    if not saved_file_paths:
                        self.logger.error(f"Failed to save any files for email item: {item_id}")
                        continue

                    # Mark each saved PDF as fetched in email state
                    for pdf_path in saved_file_paths:
                        if not self.email_state.is_fetched(pdf_path):
                            self.email_state.mark_fetched(pdf_path)
                            newly_fetched_paths.append(pdf_path)
                            self.logger.debug(f"Marked as fetched: {pdf_path}")

                    # Create processed item record for main state (to prevent re-fetching)
                    from .state_manager import ProcessedItem
                    processed_item = ProcessedItem(
                        item_id=item_id,
                        subject=subject,
                        store_name=store_name,
                        processed_at=processed_at,
                        file_paths=saved_file_paths,
                        source_type=source_type
                    )

                    # Add to main state manager
                    self.state_manager.add_processed_item(processed_item)

                    self.logger.info(f"Successfully processed email item: {item_id} - {subject}")

                except Exception as e:
                    self.logger.error(f"Error processing email item {item.get('item_id', 'unknown')}: {e}", exc_info=True)

            # Invoke callback if there are newly fetched PDFs
            if self._new_pdfs_callback and newly_fetched_paths:
                try:
                    self._new_pdfs_callback(len(newly_fetched_paths))
                except Exception as e:
                    self.logger.error(f"Error in new PDFs callback: {e}", exc_info=True)

            new_pdfs_count = len(newly_fetched_paths)
            self.logger.info(f"Email fetch complete. Fetched {new_pdfs_count} new PDFs.")
            return new_pdfs_count

        except Exception as e:
            self.logger.error(f"Error during email fetch: {e}", exc_info=True)
            return 0

    def _save_to_email_folder(self, item_subject: str, file_paths: List[str],
                             store_name: Optional[str] = None) -> List[str]:
        """
        Save files to folder named after email subject (store name) with date subfolder.

        Args:
            item_subject: Subject/title of the item
            file_paths: List of file paths to process
            store_name: Optional store name (defaults to item_subject if not provided)

        Returns:
            List of successfully saved file paths
        """
        if store_name is None:
            store_name = item_subject

        # Use base download folder directly: download_folder\<sanitized_subject>\<YYYY-MM-DD>\
        base_folder = Path(self.config.get("download_folder"))
        # We'll create a FileProcessor with base_folder; its create_store_folder will add date subfolder
        email_processor = FileProcessor(str(base_folder))

        return email_processor.process_item_files(
            item_subject=item_subject,
            file_paths=file_paths,
            store_name=store_name
        )

    def get_unprocessed_email_pdfs(self) -> List[str]:
        """
        Get list of PDFs fetched from email but not yet processed by GUI.

        Returns:
            List of PDF file paths
        """
        # Get all PDFs in email folder
        email_folder = Path(self.config.get("download_folder")) / "Email"
        if not email_folder.exists():
            return []

        all_email_pdfs = []
        for pdf_path in email_folder.rglob("*.pdf"):
            if pdf_path.is_file():
                all_email_pdfs.append(str(pdf_path.absolute()))

        # Filter to only those that are fetched but not processed
        unprocessed = []
        for pdf_path in all_email_pdfs:
            if self.email_state.is_fetched(pdf_path) and not self.email_state.is_processed(pdf_path):
                unprocessed.append(pdf_path)

        # Sort by modification time (oldest first) for FIFO processing
        unprocessed.sort(key=lambda x: os.path.getmtime(x))
        return unprocessed

    def mark_email_pdf_as_processed(self, pdf_path: str) -> None:
        """
        Mark an email-derived PDF as processed by GUI.

        Args:
            pdf_path: Path to the PDF file
        """
        if self.email_state.is_fetched(pdf_path):
            self.email_state.mark_processed(pdf_path)
            self.logger.debug(f"Marked email PDF as processed: {pdf_path}")
        else:
            self.logger.warning(f"Attempted to mark non-email PDF as processed: {pdf_path}")

    def get_email_queue_count(self) -> int:
        """
        Get count of PDFs in email queue (fetched but not processed).

        Returns:
            Number of PDFs waiting to be processed
        """
        return self.email_state.get_unprocessed_count()

    def run_once(self) -> None:
        """Run email fetching once."""
        self.logger.info("Starting email fetch run...")
        count = self.fetch_and_save_email_pdfs()
        self.logger.info(f"Email fetch run complete. Fetched {count} new PDFs.")

    def run_continuous(self, interval_minutes: int = 5) -> None:
        """
        Run email fetching continuously at specified intervals.

        Args:
            interval_minutes: Interval between fetch runs in minutes
        """
        self.logger.info(f"Starting continuous email fetching with {interval_minutes} minute interval...")
        self.running = True

        # Run once immediately on startup (fetch all unprocessed)
        self.run_once()

        while self.running:
            try:
                # Sleep in small increments to allow for graceful shutdown
                for _ in range(interval_minutes * 60):  # Convert minutes to seconds
                    if not self.running:
                        break
                    time.sleep(1)

                if self.running:
                    self.logger.info("Starting scheduled email fetch...")
                    count = self.fetch_and_save_email_pdfs()
                    self.logger.info(f"Scheduled email fetch complete. Fetched {count} new PDFs.")

            except Exception as e:
                self.logger.error(f"Error during continuous email fetching: {e}", exc_info=True)
                # Continue running even if there's an error
                time.sleep(60)  # Wait a minute before retrying

        self.logger.info("Continuous email fetching stopped.")

    def get_stats(self) -> dict:
        """
        Get email processing statistics.

        Returns:
            Dictionary with statistics
        """
        return {
            "email_fetched": self.email_state.get_fetched_count(),
            "email_processed": self.email_state.get_processed_count(),
            "email_queue": self.email_state.get_unprocessed_count(),
            "source_type": self.input_source.get_source_type(),
            "email_folder": str(Path(self.config.get("download_folder")) / "Email")
        }


def main() -> None:
    """Main entry point for email service."""
    import argparse

    parser = argparse.ArgumentParser(description="Email Processing Service for Receipt OCR")
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run email fetching once and exit"
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=5,
        help="Fetching interval in minutes for continuous mode (default: 5)"
    )
    parser.add_argument(
        "--config",
        type=str,
        help="Path to configuration file"
    )
    parser.add_argument(
        "--stats",
        action="store_true",
        help="Show email processing statistics and exit"
    )

    args = parser.parse_args()

    service = EmailProcessingService(config_path=args.config)

    if args.stats:
        stats = service.get_stats()
        print("Email Processing Service Statistics:")
        print(f"  Fetched PDFs: {stats['email_fetched']}")
        print(f"  Processed PDFs: {stats['email_processed']}")
        print(f"  Queue (waiting): {stats['email_queue']}")
        print(f"  Source type: {stats['source_type']}")
        print(f"  Email folder: {stats['email_folder']}")
        return

    if args.once:
        service.run_once()
    else:
        service.run_continuous(interval_minutes=args.interval)


if __name__ == "__main__":
    main()