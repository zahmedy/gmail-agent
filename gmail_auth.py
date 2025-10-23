# gmail_auth.py
from __future__ import annotations
import os, pathlib
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

# Read-only Gmail scope
SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

def main():
    creds = None
    token_path = pathlib.Path("token.json")

    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            # Uses your client_secret.json in the same folder
            flow = InstalledAppFlow.from_client_secrets_file("client_secret.json", SCOPES)
            creds = flow.run_local_server(port=0)
        token_path.write_text(creds.to_json())
        print(f"Saved token to {token_path.resolve()}")

    print("OAuth ready ✅")

if __name__ == "__main__":
    main()
