# Dockerfile for Geophysics OS Python Worker
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install system dependencies if needed
RUN apt-get update && apt-get install -y \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first (for better caching)
COPY requirements.txt .
COPY worker/requirements.txt ./worker/

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir -r worker/requirements.txt

# Copy worker code
COPY worker/ ./worker/

# Set Python path so imports work
ENV PYTHONPATH=/app

# Run worker
CMD ["python", "-m", "worker.main"]
