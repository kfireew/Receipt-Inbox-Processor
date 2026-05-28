"""
Main processing logic for Receipt Inbox Processor.
"""

import sys
import time
import signal
from datetime import datetime
from pathlib import Path
from typing import List, Optional
import logging

from .config import Config
from .state_manager import StateManager, ProcessedItem
from .file_input import InputSource, create_input_source
from .file_processor import FileProcessor
from .email_service import EmailProcessingService


class ReceiptInboxProcessor:
    """Main processor class that orchestrates the workflow."""

    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize the processor.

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
        self.input_source: InputSource = create_input_source(self.config)
        self.email_service = EmailProcessingService(config_path)
        self.running = False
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
                logging.StreamHandler(sys.stdout)
            ]
        )
        self.logger = logging.getLogger(__name__)

    def _setup_signal_handlers(self) -> None:
        """Setup signal handlers for graceful shutdown."""
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

    def _signal_handler(self, signum, frame) -> None:
        """Handle shutdown signals gracefully."""
        self.logger.info(f"Received signal {signum}, shutting down gracefully...")
        self.running = False

    def process_items(self, items: List[dict]) -> int:
        """
        Process a list of items.

        Args:
            items: List of item dictionaries from input source

        Returns:
            Number of items processed
        """
        processed_count = 0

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
                    item_id = StateManager.generate_item_id(subject, file_paths)

                # Check if already processed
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

                # Determine store name (for now, use subject as store name)
                store_name = subject

                self.logger.info(f"Processing item: {item_id} - {subject} ({len(file_paths)} files)")

                # Save files to organized folders
                saved_file_paths = self.file_processor.process_item_files(
                    item_subject=subject,
                    file_paths=file_paths,
                    store_name=store_name
                )

                if not saved_file_paths:
                    self.logger.error(f"Failed to save any files for item: {item_id}")
                    continue

                # Create processed item record
                processed_item = ProcessedItem(
                    item_id=item_id,
                    subject=subject,
                    store_name=store_name,
                    processed_at=processed_at,
                    file_paths=saved_file_paths,
                    source_type=source_type
                )

                # Add to state manager
                self.state_manager.add_processed_item(processed_item)

                self.logger.info(f"Successfully processed item: {item_id} - {subject}")
                processed_count += 1

            except Exception as e:
                self.logger.error(f"Error processing item {item.get('item_id', 'unknown')}: {e}", exc_info=True)

        return processed_count

    def run_once(self) -> None:
        """Run the processor once."""
        self.logger.info("Starting single processing run...")
        try:
            items = self.input_source.fetch_items()
            self.logger.info(f"Fetched {len(items)} items from {self.input_source.get_source_type()} source")
            processed_count = self.process_items(items)
            self.logger.info(f"Processing complete. Processed {processed_count} new items.")
        except Exception as e:
            self.logger.error(f"Error during processing run: {e}", exc_info=True)

    def run_continuous(self, interval_minutes: int = 5) -> None:
        """
        Run the processor continuously at specified intervals.

        Args:
            interval_minutes: Interval between processing runs in minutes
        """
        self.logger.info(f"Starting continuous processing with {interval_minutes} minute interval...")
        self.running = True

        # Run once immediately on startup
        self.run_once()

        while self.running:
            try:
                # Sleep in small increments to allow for graceful shutdown
                for _ in range(interval_minutes * 60):  # Convert minutes to seconds
                    if not self.running:
                        break
                    time.sleep(1)

                if self.running:
                    self.logger.info("Starting scheduled processing run...")
                    items = self.input_source.fetch_items()
                    self.logger.info(f"Fetched {len(items)} items from {self.input_source.get_source_type()} source")
                    processed_count = self.process_items(items)
                    self.logger.info(f"Scheduled run complete. Processed {processed_count} new items.")

            except Exception as e:
                self.logger.error(f"Error during continuous processing: {e}", exc_info=True)
                # Continue running even if there's an error
                time.sleep(60)  # Wait a minute before retrying

        self.logger.info("Continuous processing stopped.")

    def run_email_service_once(self) -> None:
        """Run email service once."""
        self.logger.info("Starting email service run...")
        try:
            self.email_service.run_once()
        except Exception as e:
            self.logger.error(f"Error during email service run: {e}", exc_info=True)

    def run_email_service_continuous(self, interval_minutes: int = 5) -> None:
        """
        Run email service continuously at specified intervals.

        Args:
            interval_minutes: Interval between email fetch runs in minutes
        """
        self.logger.info(f"Starting continuous email service with {interval_minutes} minute interval...")
        self.email_service.run_continuous(interval_minutes)

    def get_stats(self) -> dict:
        """
        Get processing statistics.

        Returns:
            Dictionary with statistics
        """
        # Get regular processing stats
        processed_items = self.state_manager.get_processed_items()
        regular_stats = {
            "total_processed": len(processed_items),
            "processed_today": len([
                item for item in processed_items
                if item.processed_at.startswith(datetime.now().strftime("%Y-%m-%d"))
            ]),
        }

        # Get email service stats
        email_stats = self.email_service.get_stats()

        return {
            **regular_stats,
            **email_stats
        }


def main() -> None:
    """Main entry point for the application."""
    import argparse

    parser = argparse.ArgumentParser(description="Receipt Inbox Processor - Process receipt-like records from email")
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run processing once and exit"
    )
    parser.add_argument(
        "--email",
        action="store_true",
        help="Run email service instead of regular processing"
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=5,
        help="Polling interval in minutes for continuous mode (default: 5)"
    )
    parser.add_argument(
        "--config",
        type=str,
        help="Path to configuration file"
    )
    parser.add_argument(
        "--stats",
        action="store_true",
        help="Show processing statistics and exit"
    )

    args = parser.parse_args()

    processor = ReceiptInboxProcessor(config_path=args.config)

    if args.stats:
        stats = processor.get_stats()
        print("Receipt Inbox Processor Statistics:")
        print(f"  Total processed items: {stats['total_processed']}")
        print(f"  Processed today: {stats['processed_today']}")
        print(f"  Source type: {stats['source_type']}")
        print(f"  Email fetched: {stats['email_fetched']}")
        print(f"  Email processed: {stats['email_processed']}")
        print(f"  Email queue: {stats['email_queue']}")
        print(f"  Download folder: {stats['download_folder']}")
        print(f"  State file: {stats['state_file']}")
        print(f"  Email folder: {stats['email_folder']}")
        return

    if args.email:
        if args.once:
            processor.run_email_service_once()
        else:
            processor.run_email_service_continuous(interval_minutes=args.interval)
    else:
        if args.once:
            processor.run_once()
        else:
            processor.run_continuous(interval_minutes=args.interval)


if __name__ == "__main__":
    main()