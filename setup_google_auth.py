#!/usr/bin/env python3
"""
Run this once to authenticate with Google and create token.json.
After that, email_responder.py refreshes the token automatically.

Usage:
    python setup_google_auth.py
"""

import os
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/drive.readonly",
]

CREDS_FILE = os.environ.get("GOOGLE_CREDENTIALS_FILE", "credentials.json")
TOKEN_FILE = os.environ.get("GOOGLE_TOKEN_FILE", "token.json")

if not os.path.exists(CREDS_FILE):
    print(f"ERROR: {CREDS_FILE} not found.")
    print("Download OAuth credentials from Google Cloud Console:")
    print("  1. Go to console.cloud.google.com")
    print("  2. APIs & Services > Credentials > Create Credentials > OAuth 2.0 Client ID")
    print("  3. Application type: Desktop App")
    print("  4. Download JSON and save as credentials.json")
    raise SystemExit(1)

flow = InstalledAppFlow.from_client_secrets_file(CREDS_FILE, SCOPES)
creds = flow.run_local_server(port=0)

with open(TOKEN_FILE, "w") as f:
    f.write(creds.to_json())

print(f"Auth complete. Token saved to {TOKEN_FILE}")
print("You can now run: python email_responder.py")
