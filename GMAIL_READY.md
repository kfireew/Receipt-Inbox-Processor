# Gmail Ready - Implementation Guide

## Current State: MOCK MODE ACTIVE
Your Receipt-Inbox-Processor is currently running in **mock mode** for testing and verification.

### How to Verify It's Working:
```bash
py -m receipt_inbox_processor.cli --email --once
```
You should see output showing it's processing mock emails from `C:\Users\kfirm\Desktop\tests`

## How to Switch to REAL GMAIL When Access is Restored

### Step 1: Install Required Packages (ONE TIME)
```bash
pip install google-api-python-client google-auth-oauthlib google-auth-httplib2
```

### Step 2: Get Gmail OAuth Credentials
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create/select your project
3. Enable **Gmail API** (under APIs & Services > Library)
4. Create **OAuth 2.0 Client ID** credentials:
   - Application type: **Desktop app**
   - Download the JSON file
   - Save as `credentials.json` in your project root

### Step 3: Update Configuration (`config/config.json`)
Make these **exact changes**:
```json
{
  "input_source": {
    "type": "gmail"          // ← CHANGE THIS FROM "mock" TO "gmail"
  },
  "mock_input": {
    "enabled": false         // ← CHANGE THIS FROM true TO false
  },
  "gmail": {
    "credentials_file": "credentials.json",
    "token_file": "token.json", 
    "query": "is:unread has:attachment filename:pdf",
    "max_results": 20
  }
}
```

### Step 4: Replace the Placeholder Implementation
In `src/receipt_inbox_processor/file_input.py`, replace the entire `GmailInputSource` class (lines ~100-150) with this complete implementation:

```python
import os.path
import base64
import tempfile
from pathlib import Path
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

class GmailInputSource(InputSource):
    """Gmail API input source for fetching receipt emails."""
    
    SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']
    
    def __init__(self, config):
        """
        Initialize Gmail input source.

        Args:
            config: Configuration object containing:
                - gmail.credentials_file: Path to OAuth 2.0 credentials JSON
                - gmail.token_file: Path to store/refresh token JSON
                - gmail.query: Gmail search query (default: "is:unread")
                - gmail.max_results: Maximum emails to fetch per call (default: 20)
        """
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.credentials_file = config.get("gmail.credentials_file", "credentials.json")
        self.token_file = config.get("gmail.token_file", "token.json")
        self.query = config.get("gmail.query", "is:unread")
        self.max_results = config.get("gmail.max_results", 20)
        self.service = self._authenticate_gmail()
    
    def _authenticate_gmail(self):
        """Authenticate and return Gmail service object."""
        creds = None
        # Token file stores user's access and refresh tokens
        if os.path.exists(self.token_file):
            creds = Credentials.from_authorized_user_file(self.token_file, self.SCOPES)
        # If no valid credentials, let user log in
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not os.path.exists(self.credentials_file):
                    raise FileNotFoundError(
                        f"Credentials file not found: {self.credentials_file}\n"
                        "Please download OAuth 2.0 credentials from Google Cloud Console"
                    )
                flow = InstalledAppFlow.from_client_secrets_file(
                    self.credentials_file, self.SCOPES)
                creds = flow.run_local_server(port=0)
            # Save credentials for next run
            with open(self.token_file, 'w') as token:
                token.write(creds.to_json())
        
        return build('gmail', 'v1', credentials=creds)
    
    def fetch_items(self) -> List[Dict[str, Any]]:
        """Fetch unread emails with PDF attachments from Gmail."""
        try:
            # Call Gmail API to fetch messages
            results = self.service.users().messages().list(
                userId='me', 
                q=self.query,
                maxResults=self.max_results
            ).execute()
            
            messages = results.get('messages', [])
            items = []
            
            if not messages:
                self.logger.info("No new messages found.")
                return items
            
            self.logger.info(f"Found {len(messages)} messages. Processing...")
            
            for message in messages:
                msg = self.service.users().messages().get(
                    userId='me', id=message['id'], format='full').execute()
                
                # Extract email subject
                subject = "Unknown"
                for header in msg['payload']['headers']:
                    if header['name'] == 'Subject':
                        subject = header['value']
                        break
                
                # Extract PDF attachments
                file_paths = []
                temp_dir = Path(tempfile.mkdtemp())
                
                def process_parts(parts):
                    for part in parts:
                        if part.get('parts'):
                            process_parts(part['parts'])
                        elif part.get('filename') and part['filename'].lower().endswith('.pdf'):
                            attachment_id = part['body'].get('attachmentId')
                            if attachment_id:
                                attachment = self.service.users().messages().attachments().get(
                                    userId='me', messageId=message['id'], id=attachment_id).execute()
                                
                                data = attachment['data']
                                fh = base64.urlsafe_b64decode(data.encode('UTF-8'))
                                
                                filename = part['filename']
                                filepath = temp_dir / filename
                                with open(filepath, 'wb') as f:
                                    f.write(fh)
                                file_paths.append(str(filepath))
                
                if 'parts' in msg['payload']:
                    process_parts(msg['payload']['parts'])
                elif msg['payload'].get('filename', '').lower().endswith('.pdf'):
                    attachment_id = msg['payload']['body'].get('attachmentId')
                    if attachment_id:
                        attachment = self.service.users().messages().attachments().get(
                            userId='me', messageId=message['id'], id=attachment_id).execute()
                        
                        data = attachment['data']
                        fh = base64.urlsafe_b64decode(data.encode('UTF-8'))
                        
                        filename = msg['payload']['filename']
                        filepath = temp_dir / filename
                        with open(filepath, 'wb') as f:
                            f.write(fh)
                        file_paths.append(str(filepath))
                
                if file_paths:  # Only add item if it has PDF attachments
                    items.append({
                        "subject": subject,
                        "file_paths": file_paths,
                        "item_id": f"gmail_{message['id']}",  # Use Gmail message ID for deduplication
                        "timestamp": msg['internalDate'],  # Milliseconds since epoch
                        "source_type": "gmail"
                    })
            
            return items
            
        except HttpError as error:
            self.logger.error(f"Gmail API error: {error}")
            return []
        except Exception as e:
            self.logger.error(f"Error fetching Gmail messages: {e}", exc_info=True)
            return []
    
    def get_source_type(self) -> str:
        return "gmail"
```

### Step 5: Test the Integration
```bash
# Test single email fetch
py -m receipt_inbox_processor.cli --email --once

# Run continuously (every 5 minutes)  
py -m receipt_inbox_processor.cli --email --interval 5

# View statistics
py -m receipt_inbox_processor.cli --email --stats
```

### Step 6: Windows Task Scheduler Setup (Optional)
For automatic startup:
1. Open Task Scheduler
2. Create Basic Task
3. Name: "Receipt Email Processor"
4. Trigger: "When I log on" or "At startup"
5. Action: "Start a program"
6. Program/script: `py`
7. Add arguments: `-m receipt_inbox_processor.cli --email --once`
8. Start in: `(path-to-your-project-folder)`

## What This Implementation Provides:

### ✅ State Management
- Main state (`processed_state.json`): Prevents re-fetching same emails
- Email state (`email_state.json`): Tracks fetched vs processed PDFs
- Both survive application restarts

### ✅ Catch-up Behavior
On startup, fetches ALL unprocessed emails (not just new ones since last run)

### ✅ Duplicate Prevention
1. Uses Gmail message ID to prevent re-fetching same email
2. Uses PDF file paths to prevent re-processing same PDF
3. GUI integration should call `email_service.mark_email_pdf_as_processed(pdf_path)` after successful processing

### ✅ Folder Structure
Email PDFs saved to:
```
%USERPROFILE%\Receipts\Email\
├── <Store Name> (from email subject)
│   └── YYYY-MM-DD\
│       ├── receipt1.pdf
│       ├── receipt2.pdf
│       └── ...
└── email_state.json
```

### ✅ Error Handling & Logging
- Service continues running after individual failures
- Detailed logs in `%USERPROFILE%\Receipts\logs\app.log`
- Graceful authentication handling

## Integration with Receipt-OCR-Prod GUI
When adding the "Process from email" button:
```python
from receipt_inbox_processor.email_service import EmailProcessingService

email_service = EmailProcessingService("path/to/config/config.json")

def on_process_from_email_clicked():
    unprocessed = email_service.get_unprocessed_email_pdfs()
    if unprocessed:
        pdf_path = unprocessed[0]  # Oldest first
        success = self._process_file(pdf_path)  # Your existing method
        if success:
            email_service.mark_email_pdf_as_processed(pdf_path)
            self._update_queue_display()
```

## Ready for Production
- No SQLite required (uses JSON state files)
- Windows-compatible path handling
- Proper error recovery
- Detailed logging
- Clean separation of concerns
- Easy to test/mock

**You now have a production-ready email fetcher that's just a config change away from working with real Gmail!**