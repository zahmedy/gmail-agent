import json, os, secrets
from dotenv import load_dotenv
from fastapi import FastAPI, Query, HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from summarize_one import fetch_latest_unread, summarize_with_openai
from db import init_db, save_summary, fetch_recent_summaries, get_summary_by_gmail_id

# ---------- Init ----------
load_dotenv()
init_db()

# Parse allowed API keys
raw_keys = os.getenv("API_KEYS", "")
API_KEYS = [k.strip() for k in raw_keys.split(",") if k.strip()]

bearer_scheme = HTTPBearer(auto_error=False)

def require_bearer_token(creds: HTTPAuthorizationCredentials = Depends(bearer_scheme)):
    if not API_KEYS:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="API authentication not configured"
        )

    if not creds or creds.scheme.lower() != "bearer" or not creds.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
        )

    token = creds.credentials
    for allowed in API_KEYS:
        if secrets.compare_digest(token, allowed):
            return

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid bearer token",
    )

# ---------- Single App Instance ----------
app = FastAPI(title="Email Summarizer Agent")

# Public routes
@app.get("/")
def root():
    return {"message": "Email Summarizer Agent"}

@app.get("/debug/env")
def debug_env():
    return {
        "API_KEYS": os.getenv("API_KEYS"),
        "OPENAI_API_KEY": bool(os.getenv("OPENAI_API_KEY")),
        "GMAIL_TOKEN_JSON": bool(os.getenv("GMAIL_TOKEN_JSON")),
    }

# Secure routes
@app.get("/api/summarize-latest")
def summarize_latest(
    mode: str = Query("json", enum=["json", "text"]),
    token_check = Depends(require_bearer_token)
):
    try:
        gmail_id, subject, sender, body = fetch_latest_unread()
        if not body:
            return {"status": "no_unread_emails"}

        # Check cache
        existing = get_summary_by_gmail_id(gmail_id)
        if existing:
            try:
                existing["summary"] = json.loads(existing.pop("summary_json"))
            except json.JSONDecodeError:
                existing["summary"] = existing.pop("summary_json")
            return {"status": "already_summarized", **existing}

        # Summarize and save
        print("Generating summary with OpenAI...")
        summary = summarize_with_openai(subject, sender, body, mode)
        print("Summary generated.")
        print("Saving summary to database...")
        row_id = save_summary(
            gmail_id=gmail_id,
            subject=subject,
            sender=sender,
            mode=mode,
            summary=summary,
        )

        return {
            "status": "created",
            "id": row_id,
            "gmail_id": gmail_id,
            "subject": subject,
            "sender": sender,
            "mode": mode,
            "summary": summary,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing email: {str(e)}")

@app.get("/api/summaries")
def list_summaries(
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
    token_check = Depends(require_bearer_token)
):
    try:
        rows = fetch_recent_summaries(limit=limit, offset=offset)
        clean_rows = []
        for r in rows:
            try:
                parsed_summary = json.loads(r["summary_json"])
            except json.JSONDecodeError:
                parsed_summary = r["summary_json"]
            clean_rows.append({
                "id": r["id"],
                "gmail_id": r["gmail_id"],
                "subject": r["subject"],
                "sender": r["sender"],
                "mode": r["mode"],
                "summary": parsed_summary,
                "created_at": r["created_at"],
            })
        return {
            "items": clean_rows,
            "limit": limit,
            "offset": offset,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching summaries: {str(e)}")