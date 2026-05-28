# Receipt Inbox Processor - Email Automation Summary

## What I've Built

I've enhanced the Receipt-Inbox-Processor to handle email automation with these key components:

### 1. Core Functionality
- **Email Processing Service**: Runs as a background service to fetch emails and save PDFs
- **Email State Management**: Tracks which PDFs have been fetched from email vs processed via GUI
- **Dual Processing Modes**: 
  - Regular processing (original mock-based functionality)
  - Email-specific processing (new Gmail-ready functionality)
- **CLI Interface**: 
  - `--email --once`: Run email fetch once
  - `--email --interval N`: Run email fetch continuously every N minutes
  - `--stats`: Show combined statistics

### 2. Key Files Created/Modified
- `src/receipt_inbox_processor/email_service.py` - Main email processing logic
- `src/receipt_inbox_processor/email_state.py` - Tracks fetched/processed PDF state
- `src/receipt_inbox_processor/main.py` - Integrated email service into main processor
- `src/receipt_inbox_processor/cli.py` - Added `--email` flag
- `config/config.json` - Added email configuration section
- `src/receipt_inbox_processor/__init__.py` - Exported new classes

### 3. How It Works
1. **Fetch Phase**: Service fetches emails (currently mock) and saves PDFs to:
   `%USERPROFILE%\Receipts\Email\<StoreName>\<YYYY-MM-DD>\`
2. **State Tracking**: Each fetched PDF is recorded in `email_state.json`
3. **GUI Integration**: When Receipt-OCR-Prod GUI processes a PDF, it should:
   - Call `email_service.mark_email_pdf_as_processed(pdf_path)`
   - This prevents double-processing
4. **Deduplication**: Uses both main state (to prevent re-fetching) and email state (to prevent re-processing)

### 4. Current Behavior (Mock Mode)
- Processes exactly one mock record: subject "Rimon Market"
- Associated files: All PDFs in `C:\Users\kfirm\Desktop\tests`
- Saves to: `%USERPROFILE%\Receipts\Email\Rimon Market\<today's date>\`
- Prevents duplicate processing via JSON state files

## How to Switch to Real Gmail Access

When you regain Gmail access, follow these steps:

### Step 1: Install Required Dependencies
Add to `pyproject.toml`:
```toml
[project.dependencies]
# ... existing dependencies ...
google-api-python-client = "^2.0"
google-auth-oauthlib = "^1.0"
google-auth-httplib2 = "^0.1"
```

Then run:
```bash
pip install -e .
```

### Step 2: Implement Gmail Input Source
Replace the `NotImplementedError` in `src/receipt_inbox_processor/file_input.py`:

```python
class GmailInputSource(InputSource):
    def __init__(self, config):
        self.config = config
        self.credentials_file = config.get("gmail.credentials_file")
        self.token_file = config.get("gmail.token_file")
        self.query = config.get("gmail.query", "is:unread")
        self.max_results = config.get("gmail.max_results", 10)
        self.service = self._authenticate_gmail()
    
    def _authenticate_gmail(self):
        """Authenticate and return Gmail service object"""
        # Implement OAuth2 flow using credentials_file and token_file
        # Return authenticated Gmail service
        
    def fetch_items(self):
        """Fetch unread emails with PDF attachments"""
        # Use self.service to:
        # 1. List messages matching self.query
        # 2. For each message, get details and check for PDF attachments
        # 3. Download PDFs to temporary files
        # 4. Return items in format: [{"subject": "...", "file_paths": [...], ...}]
        
    def get_source_type(self):
        return "gmail"
```

### Step 3: Update Configuration
Modify `config/config.json`:
```json
{
  "download_folder": "%USERPROFILE%\\Receipts",
  "polling_interval_minutes": 5,
  "log_path": "%~dp0logs\\app.log",
  "state_file": "%~dp0data\\processed_state.json",
  "mock_input": {
    "enabled": false,  // Disable mock when using real Gmail
    "subject": "Rimon Market",
    "test_pdfs_folder": "C:\\Users\\kfirm\\Desktop\\tests"
  },
  "input_source": {
    "type": "gmail"  // Change from "mock" to "gmail"
  },
  "email": {
    "enabled": true,
    "folder": "Email",
    "polling_interval_minutes": 5
  },
  "gmail": {
    "credentials_file": "path/to/credentials.json",
    "token_file": "path/to/token.json",
    "query": "is:unread has:attachment filename:pdf",
    "max_results": 20
  }
}
```

### Step 4: Obtain Gmail Credentials
1. Go to Google Cloud Console
2. Create project or select existing
3. Enable Gmail API
4. Create OAuth 2.0 Client ID credentials (Desktop app)
5. Download credentials.json
6. First run will prompt for browser authentication and save token.json

### Step 5: Test the Integration
```bash
# Test single fetch
py -m receipt_inbox_processor.cli --email --once

# Test continuous mode (every 5 minutes)
py -m receipt_inbox_processor.cli --email --interval 5

# For Windows Task Scheduler (run at startup):
# Program: py
# Arguments: -m receipt_inbox_processor.cli --email --once
# Start in: [path-to-your-project]
```

## Key Design Notes for Gmail Integration

1. **State Persistence**: The email state (`email_state.json`) survives restarts, ensuring no PDFs are missed after downtime
2. **Catch-up Behavior**: On startup, the service fetches ALL unprocessed emails (not just new ones since last run)
3. **Duplicate Prevention**: 
   - Main state prevents re-fetching same email
   - Email state prevents re-processing same PDF
4. **Folder Organization**: Email PDFs stored in `%USERPROFILE%\Receipts\Email\<Store>\<date>\` for easy GUI access
5. **Error Handling**: Service continues running even if individual fetches fail
6. **Logging**: Detailed logs in `%USERPROFILE%\Receipts\logs\app.log`

## Integration with Receipt-OCR-Prod GUI

When you add the "Process from email" button to Receipt-OCR-Prod GUI:
1. Import EmailProcessingService
2. On button click: 
   - Call `email_service.get_unprocessed_email_pdfs()[0]` to get next PDF
   - Process it using existing `_process_file()` method
   - Call `email_service.mark_email_pdf_as_processed(pdf_path)` after successful processing
3. Update queue display with `email_service.get_email_queue_count()`

The system is now ready for real Gmail access - just implement the Gmail authentication and fetching logic when you regain access!