# gmail_list.py
from __future__ import annotations
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

def get_service():
    creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    return build("gmail", "v1", credentials=creds)

def main():
    svc = get_service()
    # List latest 5 unread emails in INBOX
    results = svc.users().messages().list(
        userId="me",
        q="label:inbox is:unread",
        maxResults=5
    ).execute()

    messages = results.get("messages", [])
    if not messages:
        print("No unread emails 🎉")
        return

    for msg_meta in messages:
        msg = svc.users().messages().get(userId="me", id=msg_meta["id"], format="metadata",
                                         metadataHeaders=["Subject","From","Date"]).execute()
        headers = {h["name"]: h["value"] for h in msg["payload"].get("headers", [])}
        snippet = msg.get("snippet", "")
        print("—" * 60)
        print(f"ID:      {msg['id']}")
        print(f"From:    {headers.get('From','')}")
        print(f"Subject: {headers.get('Subject','')}")
        print(f"Date:    {headers.get('Date','')}")
        print(f"Snippet: {snippet}")

if __name__ == "__main__":
    main()
