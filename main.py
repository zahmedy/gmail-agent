from fastapi import FastAPI, Query
from summarize_one import fetch_latest_unread, summarize_with_openai

app = FastAPI(title="Email Summarizer Agent")

@app.get("/")
def root():
    return {"message": "Email Summarizer Agent"}

@app.get("/summarize-latest")
def summarize_latest(mode: str = Query("json", enum=["json", "text"])):
    """
    Summarize the latest unread email.
    mode='json' → structured output (function calling)
    mode='text' → plain bullet summary
    """
    subject, sender, body = fetch_latest_unread()
    if not body:
        return {"status": "no_unread_emails"}
    
    summary = summarize_with_openai(subject, sender, body, mode)
    return {
        "subject": subject,
        "sender": sender,
        "summary": summary,
    }