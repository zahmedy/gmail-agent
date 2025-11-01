# Use a stable base image
FROM python:3.12-slim

# Prevent Python from buffering logs (so Cloud Run logs instantly)
ENV PYTHONUNBUFFERED=1

# Set working directory inside the container
WORKDIR /app

# Copy dependency list first (for build caching)
COPY requirements.txt .

# Install dependencies efficiently
RUN pip install --no-cache-dir -r requirements.txt

# Copy all project files into the container
COPY . .

# Expose the port (optional, for clarity; Cloud Run sets $PORT automatically)
EXPOSE 8080

# Run the FastAPI app
CMD exec uvicorn main:app --host 0.0.0.0 --port $PORT

