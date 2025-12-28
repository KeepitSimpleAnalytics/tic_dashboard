FROM python:3.11-slim

WORKDIR /app

# Install curl for health check
RUN apt-get update && apt-get install -y curl && rm -rf /var/lib/apt/lists/*

# Copy all source files first
COPY pyproject.toml .
COPY src/ ./src/

# Install dependencies using pip directly
RUN pip install --no-cache-dir \
    fastapi>=0.109.0 \
    uvicorn[standard]>=0.27.0 \
    clickhouse-connect>=0.7.0 \
    pydantic>=2.5.0 \
    pydantic-settings>=2.1.0 \
    python-socketio>=5.10.0 \
    httpx>=0.26.0

# Expose port
EXPOSE 8050

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8050/health || exit 1

# Run the application
CMD ["uvicorn", "src.dashboard_api.main:app", "--host", "0.0.0.0", "--port", "8050"]
