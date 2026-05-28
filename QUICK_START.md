# Quick Start Guide

## Current Status (Mock Mode)
The system is currently running in mock mode for testing.

### To Test Mock Mode:
```bash
# Run once (processes mock emails)
py -m receipt_inbox_processor.cli --email --once

# Run continuously (every 5 minutes)
py -m receipt_inbox_processor.cli --email --interval 5

# View statistics
py -m receipt_inbox_processor.cli --email --stats
```

### Expected Output:
```
2026-05-14 01:58:41,121 - receipt_inbox_processor.main - INFO - Starting email service run...
2026-05-14 01:58:41,121 - receipt_inbox_processor.email_service - INFO - Starting email fetch run...
2026-05-14 01:58:41,121 - receipt_inbox_processor.email_service - INFO - Fetching emails...
2026-05-14 01:58:41,126 - receipt_inbox_processor.email_service - INFO - Fetched 1 items from mock source
2026-05-14 01:58:41,127 - receipt_inbox_processor.email_service - INFO - Processing email item: c602cdaf4b25b7d3 - Rimon Market (10 files)
2026-05-14 01:58:41,163 - receipt_inbox_processor.email_service - INFO - Successfully processed email item: c602cdaf4b25b7d3 - Rimon Market
2026-05-14 01:58:41,163 - receipt_inbox_processor.email_service - INFO - Email fetch complete. Fetched 10 new PDFs.
2026-05-14 01:58:41,164 - receipt_inbox_processor.email_service - INFO - Email fetch run complete. Fetched 10 new PDFs.
```

### Files Created:
- Processed PDFs: `%USERPROFILE%\Receipts\Email\Rimon Market\<today's date>\`
- State files: 
  - `data\processed_state.json` (main deduplication)
  - `data\email_state.json` (email-specific tracking)
- Logs: `logs\app.log`

## When You Have Gmail Access

### 1. Install Dependencies
```bash
pip install google-api-python-client google-auth-oauthlib google-auth-httplib2
```

### 2. Get Gmail Credentials
1. Go to Google Cloud Console
2. Create/select project
3. Enable Gmail API
4. Create OAuth 2.0 Desktop app credentials
5. Download as `credentials.json` (place in project root)

### 3. Update Config (`config/config.json`)
```json
{
  "input_source": {
    "type": "gmail"
  },
  "mock_input": {
    "enabled": false
  },
  "gmail": {
    "credentials_file": "credentials.json",
    "token_file": "token.json",
    "query": "is:unread has:attachment filename:pdf",
    "max_results": 20
  }
}
```

### 4. Implement Gmail Fetching
Replace `GmailInputSource.fetch_items()` in `src/receipt_inbox_processor/file_input.py` with real Gmail API code (see README_GMAIL_INTEGRATION.md for full implementation).

### 5. Run & Test
```bash
# Test single fetch
py -m receipt_inbox_processor.cli --email --once

# For Task Scheduler (run at startup):
# Program: py
# Arguments: -m receipt_inbox_processor.cli --email --once
# Start in: [project path]
```

## Key Features
- ✅ State persistence survives restarts
- ✅ Catch-up behavior (processes all unprocessed on startup)
- ✅ Duplicate prevention (two-layer state system)
- ✅ Error resilience (continues after failures)
- ✅ Detailed logging
- ✅ Windows Task Scheduler ready
- ✅ PyInstaller packageable
- ✅ GUI integration ready

## Next Steps
1. Test mock mode to verify basic functionality
2. When Gmail access returns, implement Gmail fetching
3. Update config to use Gmail
4. Test with real emails
5. Integrate with Receipt-OCR-Prod GUI "Process from email" button