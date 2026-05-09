import os
import base64
import pandas as pd
from pathlib import Path
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']

output_folder = Path("data-fietsvergoedingen")
folder = Path("data-ophalen/fietsvergoedingen")
credentials = folder / "credentials.json"

# ✅ token.json staat in de project root, niet in de subfolder
ROOT = Path(__file__).resolve().parent.parent.parent
TOKEN_PATH = ROOT / "token.json"

def authenticate():
    creds = None

    # ✅ Laad bestaande token uit project root
    if TOKEN_PATH.exists():
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)

    # ✅ Vernieuw token als het verlopen is (geen nieuwe login nodig)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        with open(TOKEN_PATH, 'w') as token:
            token.write(creds.to_json())
        return creds

    # ✅ Geen token → nieuwe login via console (werkt op headless server)
    if not creds or not creds.valid:
        flow = InstalledAppFlow.from_client_secrets_file(credentials, SCOPES)
        creds = flow.run_console()  # ← geen browser nodig, werkt via terminal
        with open(TOKEN_PATH, 'w') as token:
            token.write(creds.to_json())

    return creds

def get_header(headers, name):
    for h in headers:
        if h['name'] == name:
            return h['value']
    return ""

def extract_body(payload):
    # Case 1: body in de payload
    if 'data' in payload.get('body', {}):
        data = payload['body']['data']
        return base64.urlsafe_b64decode(data).decode('utf-8', errors='ignore')
    
    # Case 2: payload is een multi-part message
    if 'parts' in payload:
        for part in payload['parts']:
            mime_type = part.get('mimeType', '')
            
            if mime_type == 'text/plain':
                data = part['body'].get('data')
                if data:
                    return base64.urlsafe_b64decode(data).decode('utf-8', errors='ignore')
            
            if mime_type == 'text/html':
                data = part['body'].get('data')
                if data:
                    return base64.urlsafe_b64decode(data).decode('utf-8', errors='ignore')
            
            # Recursive search (nested parts)
            if 'parts' in part:
                result = extract_body(part)
                if result:
                    return result
    
    return ""

def fetch_emails(service, max_results=50):
    results = service.users().messages().list(userId='me', maxResults=max_results).execute()
    messages = results.get('messages', [])
    email_data = []

    for msg in messages:
        msg_detail = service.users().messages().get(
            userId='me',
            id=msg['id'],
            format='full'
        ).execute()

        payload = msg_detail['payload']
        headers = payload['headers']
        body = extract_body(payload)

        email_data.append([{
            'id': msg['id'],
            'threadId': msg_detail['threadId'],
            'subject': get_header(headers, 'Subject'),
            'from': get_header(headers, 'From'),
            'date': get_header(headers, 'Date'),
            'body': body
        }])

    return email_data

def save_data(data):
    num_saved = 0
    os.makedirs(output_folder, exist_ok=True)
    os.makedirs(output_folder / 'mails_JSON', exist_ok=True)
    
    for email in data:
        df = pd.DataFrame(email)
        filename = email[0]["date"].replace(' ', '_').replace(',', '').replace(':', '')
        
        # ✅ glob werkt niet met os.path.exists, gebruik Path.glob
        existing = list((output_folder / 'mails_JSON').glob(f'{filename}.*'))
        if not existing:
            df.to_json(output_folder / f'mails_JSON/{filename}.json', orient='records', indent=2)
            num_saved += 1

    return num_saved

def main():
    creds = authenticate()
    service = build('gmail', 'v1', credentials=creds)
    emails = fetch_emails(service, max_results=100)
    num_saved = save_data(emails)
    print(f"Successvol {num_saved} emails in JSON opgeslagen!")

if __name__ == '__main__':
    main()
