docker buildx build --platform linux/amd64 -t gmail-agent-image .
docker tag gmail-agent-image us-central1-docker.pkg.dev/gmail-agent-475923/gmail-agent/gmail-agent:latest
docker push us-central1-docker.pkg.dev/gmail-agent-475923/gmail-agent/gmail-agent:latest

gcloud run deploy gmail-agent \
  --image=us-central1-docker.pkg.dev/gmail-agent-475923/gmail-agent/gmail-agent:latest \
  --platform=managed \
  --region=us-central1 \
  --allow-unauthenticated \
  --port=8080 \
  --update-secrets=OPENAI_API_KEY=OPENAI_API_KEY:latest,API_KEYS=API_KEYS:latest,GMAIL_TOKEN_JSON=GMAIL_TOKEN_JSON:latest