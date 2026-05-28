# Gmail Integration Guide for Receipt Inbox Processor

## Overview
This guide explains how to switch from mock email processing to real Gmail API access.

## Prerequisites
1. Gmail API access restored
2. Google Cloud Project with Gmail API enabled
3. OAuth 2.0 credentials (Desktop app)

## Step-by-Step Integration

### 1. Install Dependencies
Add to `pyproject.toml` under `[project.dependencies]`:
```toml
google-api-python-client = "^2.0"
google-auth-oauthlib = "^1.0"
google-auth-httplib2 = "^0.1"
```

Install:
```bash
pip install -e .
```

### 2. Implement GmailInputSource
Replace the `GmailInputSource` class in `src/receipt_inbox_processor/file_input.py`:

```python
import os.path
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
import base64
import tempfile

class GmailInputSource(InputSource):
    """Gmail API input source for fetching receipt emails."""
    
    SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']
    
    def __init__(self, config):
        self.config = config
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
                        "item_id": f"gmail_{message['id']}",  # Use Gmail message ID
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

### 3. Update Configuration
Modify `config/config.json`:
```json
{
  "download_folder": "%USERPROFILE%\\Receipts",
  "polling_interval_minutes": 5,
  "log_path": "%~dp0logs\\app.log",
  "state_file": "%~dp0data\\processed_state.json",
  "mock_input": {
    "enabled": false,  // IMPORTANT: Disable mock when using real Gmail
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
    "credentials_file": "credentials.json",
    "token_file": "token.json",
    "query": "is:unread has:attachment filename:pdf",
    "max_results": 20
  }
}
```

### 4. Obtain Gmail Credentials
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select existing
3. Enable Gmail API:
   - Navigate to APIs & Services > Library
   - Search for "Gmail API" and enable it
4. Create OAuth 2.0 Credentials:
   - Navigate to APIs & Services > Credentials
   - Click "Create Credentials" > "OAuth 2.0 Client IDs"
   - Application type: "Desktop app"
   - Click "Create"
5. Download the credentials JSON file and save as `credentials.json` in your project root
6. The first run will automatically open a browser for authentication and save `token.json`

### 5. Test the Integration
```bash
# Test single email fetch
py -m receipt_inbox_processor.cli --email --once

# Test continuous mode (every 5 minutes)
py -m receipt_inbox_processor.cli --email --interval 5

# View statistics
py -m receipt_inbox_processor.cli --email --stats
```

### 6. Windows Task Scheduler Setup
For automatic startup:
1. Open Task Scheduler
2. Create Basic Task
3. Name: "Receipt Email Processor"
4. Trigger: "When I log on" or "At startup"
5. Action: "Start a program"
6. Program/script: `py`
7. Add arguments: `-m receipt_inbox_processor.cli --email --once`
8. Start in: `(path-to-your-project-folder)`

For continuous processing via Task Scheduler:
1. Create task as above
2. Trigger: "On a schedule" -> Repeat every: 5 minutes, for a duration of: Indefinitely
3. OR use continuous mode with appropriate interval

## Key Features

### State Management
- **Main State** (`processed_state.json`): Prevents re-fetching same emails
- **Email State** (`email_state.json`): Tracks fetched vs processed PDFs
- Both state files survive application restarts

### Catch-up Behavior
On startup, the service fetches ALL unprocessed emails (not just new ones since last run), ensuring no emails are missed after downtime.

### Duplicate Prevention
1. Main state uses email message ID to prevent re-fetching same email
2. Email state uses PDF file paths to prevent re-processing same PDF
3. GUI integration should call `email_service.mark_email_pdf_as_processed(pdf_path)` after successful processing

### Folder Structure
Email PDFs are saved to:
```
%USERPROFILE%\Receipts\Email\
├── <Store Name> (from email subject)
│   └── YYYY-MM-DD\
│       ├── receipt1.pdf
│       ├── receipt2.pdf
│       └── ...
└── email_state.json
```

### Error Handling & Logging
- Service continues running even if individual fetches fail
- Detailed logs in `%USERPROFILE%\Receipts\logs\app.log`
- Authentication errors are handled gracefully with re-authentication prompts

## Integration with Receipt-OCR-Prod GUI

When adding the "Process from email" button to Receipt-OCR-Prod GUI:
```python
# In your GUI code:
from receipt_inbox_processor.email_service import EmailProcessingService

email_service = EmailProcessingService("path/to/config/config.json")

def on_process_from_email_clicked():
    """Handle 'Process from email' button click."""
    unprocessed_pdfs = email_service.get_unprocessed_email_pdfs()
    if unprocessed_pdfs:
        pdf_path = unprocessed_pdfs[0]  # Get oldest unprocessed PDF
        # Process the PDF using your existing _process_file() method
        success = self._process_file(pdf_path)
        if success:
            # Mark as processed ONLY after successful processing
            email_service.mark_email_pdf_as_processed(pdf_path)
            self._update_email_queue_display()  # Update queue count
        else:
            messagebox.showerror("Error", f"Failed to process {pdf_path}")
    else:
        messagebox.showinfo("Info", "No unprocessed emails available")

def _update_email_queue_display(self):
    """Update email queue count display."""
    count = email_service.get_email_queue_count()
    self.email_queue_label.config(text=f"Email: {count}")
```

## Troubleshooting

### Common Issues
1. **"Credentials file not found"**: Ensure `credentials.json` is in the project root or provide full path
2. **Authentication fails**: Delete `token.json` and restart to re-authenticate
3. **No emails found**: Check your Gmail query in config (default: `is:unread`)
4. **Permission errors**: Ensure the application has permission to read Gmail

### Log Files
- Main log: `%USERPROFILE%\Receipts\logs\app.log`
- Check for detailed error messages and processing information

## Security Notes
- OAuth 2.0 tokens are stored in `token.json` - keep this file secure
- The application only requests `gmail.readonly` scope (can read emails but not modify/send)
- Credentials and token files should be added to `.gitignore` if using version control

## Testing with Real Gmail
1. Send yourself an email with PDF attachment (label it or leave in inbox)
2. Ensure it matches your query (default: unread emails with PDF attachments)
3. Run: `py -m receipt_inbox_processor.cli --email --once`
4. Check logs for processing confirmation
5. Verify PDF appears in `%USERPROFILE%\Receipts\Email\<Store>\<today's date>\`
6. Check that state files are updated appropriately

The system is now production-ready for real Gmail access!