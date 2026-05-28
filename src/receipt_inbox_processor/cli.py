"""
CLI entry point for Receipt Inbox Processor.
"""

import sys
from .main import main


def main_cli() -> None:
    """CLI entry point."""
    main()


if __name__ == "__main__":
    main_cli()