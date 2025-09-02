# Multi-stage Dockerfile for AI-Powered Train Traffic Control System

# Base stage with common dependencies
FROM python:3.11-slim as base

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Create app user
RUN useradd --create-home --shell /bin/bash app

# Set work directory
WORKDIR /app

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create necessary directories
RUN mkdir -p logs data models/saved_models && \
    chown -R app:app /app

# Switch to app user
USER app

# Development stage
FROM base as development

ENV DEBUG=true

# Install development dependencies
USER root
RUN pip install --no-cache-dir pytest pytest-asyncio pytest-cov black flake8 mypy

USER app

# Expose ports
EXPOSE 8000 8501

# Default command for development
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

# Production API stage
FROM base as production

ENV DEBUG=false

# Install production WSGI server
USER root
RUN pip install --no-cache-dir gunicorn

USER app

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Production command
CMD ["gunicorn", "app.main:app", \
     "--bind", "0.0.0.0:8000", \
     "--workers", "4", \
     "--worker-class", "uvicorn.workers.UvicornWorker", \
     "--timeout", "120", \
     "--keep-alive", "5", \
     "--max-requests", "1000", \
     "--max-requests-jitter", "100", \
     "--preload", \
     "--access-logfile", "-", \
     "--error-logfile", "-"]

# Dashboard stage
FROM base as dashboard

# Install Streamlit dependencies
USER root
RUN pip install --no-cache-dir streamlit plotly

USER app

# Expose port
EXPOSE 8501

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8501 || exit 1

# Dashboard command
CMD ["streamlit", "run", "dashboard/main.py", \
     "--server.port", "8501", \
     "--server.address", "0.0.0.0", \
     "--server.headless", "true", \
     "--server.enableCORS", "false", \
     "--server.enableXsrfProtection", "true", \
     "--browser.gatherUsageStats", "false"]

# Monitoring stage
FROM base as monitoring

# Monitoring service command
CMD ["python", "-m", "app.monitoring_service"]

# Testing stage
FROM development as testing

# Copy test files
COPY tests/ tests/

# Install test dependencies
USER root
RUN pip install --no-cache-dir pytest-xdist pytest-mock

USER app

# Run tests
CMD ["python", "-m", "pytest", "tests/", "-v", "--cov=app", "--cov=models"]

# Documentation stage
FROM node:18-alpine as docs

WORKDIR /docs

# Copy documentation files
COPY docs/ .
COPY README.md .

# Install documentation tools
RUN npm install -g @gitbook/cli

# Build documentation
RUN gitbook build

# Serve documentation
EXPOSE 4000
CMD ["gitbook", "serve", "--port", "4000"]