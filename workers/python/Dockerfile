# Dockerfile for Geophysics OS Python Worker
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Copy requirements first (for better caching)
# Only runtime dependencies (no pytest, no dev tools)
COPY requirements.txt .
COPY worker/requirements.txt ./worker/

# Install Python dependencies (runtime only)
RUN pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir -r worker/requirements.txt

# Copy worker code
COPY worker/ ./worker/

# Set Python path so imports work
ENV PYTHONPATH=/app

# Run worker
CMD ["python", "-m", "worker.main"]
