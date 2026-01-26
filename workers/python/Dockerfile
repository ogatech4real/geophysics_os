# Dockerfile for Geophysics OS Python Worker
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Copy requirements first (for better caching)
# Only runtime dependencies (no pytest, no dev tools)
# Build context should be repository root for this to work
COPY workers/python/requirements.txt .
COPY workers/python/worker/requirements.txt ./worker/

# Install Python dependencies (runtime only)
RUN pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir -r worker/requirements.txt

# Copy engine code (needed for geophos_engine imports)
# Build context must be repository root
COPY engine/kernel/python/geophos_engine ./geophos_engine

# Copy worker code
COPY workers/python/worker/ ./worker/

# Set Python path so imports work
ENV PYTHONPATH=/app

# Run worker
CMD ["python", "-m", "worker.main"]
