# Receipt Inbox Processor

A Windows-friendly local Python automation project for processing receipt-like records from email. Designed to work hand-in-hand with Receipt OCR Prod.

## Overview

This program processes email-like records (initially mock data) containing PDF attachments, saves them to organized folders, and maintains a processed state to prevent duplicate processing. It's designed so that Gmail API polling can be plugged in later with minimal changes.

## Features

- ✅ Mock input source with exactly one record (subject: "Rimon Market")
- ✅ PDF file organization by store name and date
- ✅ JSON-based state management to prevent duplicate processing
- ✅ Easy input source swapping (designed for future Gmail API integration)
- ✅ CLI with single-run and continuous modes
- ✅ Windows Task Scheduler support
- ✅ Catch-up behavior after downtime
- ✅ Comprehensive logging
- ✅ Configuration file support
- ✅ Production-friendly code with type hints and error handling

## Project Structure

```
receipt-inbox-processor/
├── src/
│   └── receipt_inbox_processor/
│       ├── __init__.py
│       ├── config.py              # Configuration management
│       ├── state_manager.py       # JSON state management
│       ├── file_input.py          # Input source interface (mock + placeholder for Gmail)
│       ├── file_processor.py      # File saving and organization
│       ├── main.py                # Main processing logic
│       └── cli.py                 # CLI entry point
├── config/
│   └── config.json                # Configuration file
├── data/                          # JSON state files
├── logs/                          # Log files
├── tests/                         # Unit tests
├── pyproject.toml                 # Project configuration
└── README.md                      # This file
```

## Installation

1. **Clone or copy the project** to your desired location

2. **Install dependencies**:
   ```bash
   pip install -e .
   ```

3. **Review and adjust configuration** in `config/config.json` if needed:
   - `download_folder`: Where receipts will be saved (default: `%USERPROFILE%\Receipts`)
   - `polling_interval_minutes`: How often to check for new items in continuous mode
   - `mock_input.test_pdfs_folder`: Folder containing test PDFs (default: `C:\Users\kfirm\Desktop\tests`)

## Usage

### Running Once

```bash
receipt-inbox-processor --once
```

### Running Continuously

```bash
receipt-inbox-processor --interval 10  # Check every 10 minutes
```

### Viewing Statistics

```bash
receipt-inbox-processor --stats
```

### With Custom Config

```bash
receipt-inbox-processor --config path/to/custom/config.json --once
```

## Windows Task Scheduler Setup

To run automatically on Windows startup:

1. Open Task Scheduler
2. Create Basic Task
3. Name: "Receipt Inbox Processor"
4. Trigger: "When I log on" or "At startup"
5. Action: "Start a program"
6. Program/script: `python` (or full path to python.exe)
7. Add arguments: `-m receipt_inbox_processor.cli --once`
8. Start in: `(path to your project folder)`

For continuous processing via Task Scheduler (runs every N minutes):

1. Create task as above
2. Trigger: "On a schedule" -> Repeat every: 5 minutes, for a duration of: Indefinitely
3. Or use the continuous mode with appropriate interval

## Configuration Details

The config file (`config/config.json`) supports:

- `download_folder`: Base directory for saving receipts
- `polling_interval_minutes`: Interval for continuous mode
- `log_path`: Path to log file
- `state_file`: Path to JSON state file
- `mock_input`: Settings for mock input source
  - `enabled`: Whether mock source is active
  - `subject`: Email subject to use for mock record
  - `test_pdfs_folder`: Folder containing test PDFs
- `input_source`: 
  - `type`: Either "mock" or "gmail" (gmail not yet implemented)

## How It Works

1. **Input**: Fetches items from the input source (currently mock)
2. **Deduplication**: Checks JSON state to see if item was already processed
3. **Processing**: Saves PDFs to organized folders (`download_folder\store_name\YYYY-MM-DD\`)
4. **State Update**: Records processed item in JSON state
5. **Logging**: Logs all activities to both console and file

## Future Gmail Integration

The code is designed for easy Gmail API integration:

1. Implement the `GmailInputSource` class in `file_input.py`
2. Update the factory function `create_input_source` to use Gmail when configured
3. Add Gmail credentials to config
4. Set `input_source.type` to "gmail" in config

## Testing

Run unit tests with:
```bash
python -m pytest tests/
```

## Requirements

- Python 3.8+
- Windows OS (for path sanitization, but should work on other OSes)
- Dependencies listed in pyproject.toml (none required beyond standard library for core functionality)

## License

MIT