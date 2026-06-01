# Production-grade Multi-stage Dockerfile for Legal RAG System
# Stage 1: Builder
FROM python:3.11-slim AS builder

WORKDIR /build

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    git \
    && rm -rf /var/lib/apt/lists/*

# Copy pyproject.toml first for better layer caching
COPY pyproject.toml README.md ./

# Force wheel rebuild (cache bust)
ENV REBUILD_WHEELS=1

# Build wheels - including all project dependencies
RUN pip install --upgrade pip setuptools wheel && \
    pip wheel --no-cache-dir --wheel-dir /build/wheels -e .

# Stage 2: Runtime
FROM python:3.11-slim

LABEL maintainer="Legal Tech Team"
LABEL description="Production-grade Legal RAG System with LangGraph and Pinecone"

WORKDIR /app

# Install only necessary runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user for security
RUN useradd -m -u 1000 -s /sbin/nologin appuser

# Copy wheels from builder
COPY --from=builder /build/wheels /wheels

# Install Python dependencies
RUN pip install --no-cache-dir --no-warn-script-location /wheels/* && \
    rm -rf /wheels && \
    pip cache purge

# Copy application code
COPY --chown=appuser:appuser . .

# Create necessary data directories
RUN mkdir -p /app/data/documents /app/logs && \
    chown -R appuser:appuser /app/data /app/logs && \
    chmod 755 /app/data /app/logs

# Switch to non-root user
USER appuser

# Environment variables for production
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app

# Expose port
EXPOSE 8000

# Health check with improved logic
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Production entry point with multiple workers
CMD ["uvicorn", "app.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--workers", "4", \
     "--access-log"]

