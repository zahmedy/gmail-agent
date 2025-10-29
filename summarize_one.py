from __future__ import annotations
import base64, re
from typing import Optional
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build 
from dotenv import load_dotenv
from openai import OpenAI

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

def get_service():
    creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    return build("gmail", "v1", credentials=creds)

def _strip_html(html: str) -> str:
    text = re.sub(r"(?is)<(script|style).*?>.*?(</\1>)", "", html)
    text = re.sub(r"(?s)<br\s*/?>", "\n", text)
    text = re.sub(r"(?s)</p>", "\n\n", text)
    text = re.sub(r"(?s)<.*?>", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()

def _decode_body(data_b64: str) -> str:
    return base64.urlsafe_b64decode(data_b64 + "==").decode("utf-8", errors="ignore")

def _extract_text_from_payload(payload) -> str:
    """Prefer text/plain; fallback to text/html; recurse into parts if needed."""
    mime = payload.get("mimeType", "")
    body = payload.get("body", {}) or {}
    data = body.get("data")

    if mime == "text/plain" and data:
        return _decode_body(data)
    if mime == "text/html" and data:
        return _strip_html(_decode_body(data))
    
    parts = payload.get("parts", []) or []
    texts = []
    for p in parts:
        t = _extract_text_from_payload(p)
        if t:
            texts.append(t)
    return "\n\n".join([t for t in texts if t]).strip()

def fetch_latest_unread():
    svc = get_service()
    res = svc.users().messages().list(
        userId="me", 
        q="label:inbox is:unread", 
        maxResults=1
    ).execute()

    msgs = res.get("messages", [])
    if not msgs:
        return None, None, None, None
    
    gmail_id = msgs[0]["id"]
    msg = svc.users().messages().get(userId="me", id=msgs[0]["id"], format="full").execute()
    headers = {h["name"]: h["value"] for h in msg["payload"].get("headers", [])}
    subject = headers.get("Subject", "(no subject)")
    sender = headers.get("From", "(unknown)")
    body_text = _extract_text_from_payload(msg["payload"]) or msg.get("snippet", "")

    print(f"Fetched latest unread gmail_id: {gmail_id} email: {subject} from {sender}")
    
    return gmail_id, subject, sender, body_text

def summarize_with_openai(subject: str, sender: str, body: str, mode: str = "json") -> dict | str:
    """
    Summarize an email using OpenAI.
    mode='json'  → structured function-calling output
    mode='text'  → plain bullet-point summary
    """
    load_dotenv()
    client = OpenAI()

    # Common prompt
    system = (
        "You are an assistant that summarizes emails clearly and concisely."
    )
    user = f"Subject: {subject}\nFrom: {sender}\n\n{body}"

    if mode == "text":
        # Plain text version
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": f"Summarize this email with bullets and action items:\n\n{user}"}
            ],
            temperature=0.2,
        )
        return response.choices[0].message.content.strip()

    elif mode == "json":
        import json

        load_dotenv()
        client = OpenAI()

        functions = [
            {
                "name": "summarize_email",
                "description": "Summarize an email into structured fields.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "tl_dr": {"type": "string", "description": "One-sentence summary"},
                        "key_points": {"type": "array", "items": {"type": "string"}},
                        "action_items": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "owner": {"type": "string"},
                                    "task": {"type": "string"},
                                    "due": {"type": "string"}
                                }
                            }
                        }
                    },
                    "required": ["tl_dr", "key_points", "action_items"]
                }
            }
        ]

        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You summarize emails clearly and concisely."},
                {"role": "user", "content": f"Subject: {subject}\nFrom: {sender}\n\n{body}\n\nReturn the JSON fields requested."}
            ],
            functions=functions,
            function_call={"name": "summarize_email"},  # force structured output
            temperature=0.2,
        )

        # NEW: access the function call via object attributes
        msg = resp.choices[0].message
        if msg.function_call is None or not getattr(msg.function_call, "arguments", None):
            # Fallback: model didn't return a function call for some reason
            return {"tl_dr": "", "key_points": [], "action_items": []}

        args_json = msg.function_call.arguments  # this is a JSON string
        summary_obj = json.loads(args_json)
        return summary_obj

    else:
        raise ValueError("mode must be 'json' or 'text'")


if __name__ == "__main__":
    subject, sender , body = fetch_latest_unread()
    if not body:
        print("No unread emails found.")
    else:
        print(f"--- SUBJECT: {subject}\n--- FROM: {sender}\n")
        summary = summarize_with_openai(subject, sender, body)
        print(summary)