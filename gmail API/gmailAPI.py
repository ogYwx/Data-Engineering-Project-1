import os
import base64
import pandas as pd
from pathlib import Path
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = ['https://www.googleapis.com/auth/gmail.readonly'] # moet alleen mails kunnen lezen

folder = Path("gmail API")
credentials = folder / "credentials.json"

def authenticate():
    creds = None
    if os.path.exists('token.json'):
        creds = Credentials.from_authorized_user_file('token.json', SCOPES) # zodat je niet de hele tijd manueel in moet loggen
    else:
        flow = InstalledAppFlow.from_client_secrets_file(credentials, SCOPES)
        creds = flow.run_local_server(port=0)
        with open('token.json', 'w') as token:
            token.write(creds.to_json())
    return creds

def get_header(headers, name):
    for h in headers:
        if h['name'] == name:
            return h['value']
    return ""

def fetch_emails(service, max_results=50):
    results = service.users().messages().list(userId='me',maxResults=max_results).execute()

    messages = results.get('messages', [])
    email_data = []

    for msg in messages:
        msg_detail = service.users().messages().get(
            userId='me',
            id=msg['id'],
            format='metadata',
            metadataHeaders=['Subject', 'From', 'Date']
        ).execute()

        headers = msg_detail['payload']['headers']

        email_data.append({
            'id': msg['id'],
            'threadId': msg_detail['threadId'],
            'subject': get_header(headers, 'Subject'),
            'from': get_header(headers, 'From'),
            'date': get_header(headers, 'Date'),
            'snippet': msg_detail.get('snippet', '')
        })

    return email_data

def save_data(data):
    df = pd.DataFrame(data)
    df.to_csv(folder / 'mails (CSV)/emails.csv', index=False)
    df.to_json(folder / 'mails (JSON)/emails.json', orient='records', indent=2)

def main():
    creds = authenticate()
    service = build('gmail', 'v1', credentials=creds)

    emails = fetch_emails(service, max_results=100)
    save_data(emails)

    print(f"Successvol {len(emails)} emails in CSV en JSON opgeslagen!")

if __name__ == '__main__':
    main()