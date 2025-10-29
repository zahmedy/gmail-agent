from fastapi import FastAPI, Query, Header, HTTPException, status, Depends 
from summarize_one import fetch_latest_unread, summarize_with_openai
from db import init_db, save_summary, fetch_recent_summaries, get_summary_by_gmail_id   
import json
import os
from dotenv import load_dotenv

# Initialize 
load_dotenv()
init_db()

EXPECTED_API_KEY = os.getenv("API_KEY")
print("Loaded API_KEY? ", "yes" if EXPECTED_API_KEY else "no")  # optional debug

def require_api_key(x_api_key: str = Header(None)):
    print("DEBUG: require_api_key called, header X-API-Key =", x_api_key)
    if EXPECTED_API_KEY is None:
        print("DEBUG: EXPECTED_API_KEY is None -> allowing request (dev mode)")
        # dev fallback: if you forgot to set API_KEY, don't block yourself 
        return 
    if x_api_key != EXPECTED_API_KEY:
        print("DEBUG: rejecting request, wrong or missing key")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )

app = FastAPI(title="Email Summarizer Agent")

@app.get("/")
def root(dep=Depends(require_api_key)):
    return {"message": "Email Summarizer Agent"}

@app.get("/summarize-latest")
def summarize_latest(
    mode: str = Query("json", enum=["json", "text"]),
    dep=Depends(require_api_key),
    ):
    """
    Summarize the latest unread email.
    mode='json' → structured output (function calling)
    mode='text' → plain bullet summary
    """
    gmail_id, subject, sender, body = fetch_latest_unread()
    if not body:
        return {"status": "no_unread_emails"}
    
    # 1 check if we have email saved
    existing = get_summary_by_gmail_id(gmail_id)
    if existing:
        try:
            existing["summary"] = json.loads(existing.pop("summary_json"))
        except json.JSONDecodeError:
            existing["summary"] = existing.pop("summary_json")
        return {"status": "already_summarized", **existing}
    
    # 2 Else summarize, save, return
    summary = summarize_with_openai(subject, sender, body, mode)

    # Optional: fetch the Gmail message id if you want to avoid duplicates later
    row_id = save_summary(gmail_id=gmail_id, subject=subject, sender=sender, mode=mode, summary=summary)

    return {"id": row_id, "subject": subject, "sender": sender, "mode": mode, "summary": summary}

@app.get("/summaries")
def list_summaries(
    limit: int = Query(10, ge=1, le=100), 
    offset: int = Query(0, ge=0),
    dep = Depends(require_api_key),
    ):
    rows = fetch_recent_summaries(limit=limit, offset=offset)
    # Convert stored JSON/text to Python objects for convenience
    for r in rows:
        try:
            r["summary"] = json.loads(r.pop("summary_json"))
        except json.JSONDecodeError:
            r["summary"] = r.pop("summary_json")  # was plain text
    return {"items": rows, "limit": limit, "offset": offset}