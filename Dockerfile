# ZippyGo V2 Multi-Room Voice Agent - Production Dockerfile
# Optimized for AWS Fargate with linux/amd64 platform

FROM --platform=linux/amd64 python:3.11-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    curl \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Install silero plugin and force model download during build
RUN pip install livekit-plugins-silero==1.2.5

# Force model download into the image during build (this caches the model)
RUN python -c "from livekit.plugins import silero; silero.VAD.load()" || echo "Silero model download failed, will download at runtime"

# Copy application code
COPY . .

# Create non-root user for security
RUN useradd --create-home --shell /bin/bash app && \
    chown -R app:app /app
USER app

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8080/health || exit 1

# Expose health check port
EXPOSE 8080

# Set environment variables
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

# Default command - can be overridden
CMD ["python", "main.py"]