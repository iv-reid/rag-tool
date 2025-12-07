FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy project metadata and source code
COPY pyproject.toml README.md /app/
COPY shared/ /app/shared/
COPY libs/ /app/libs/
COPY services/ /app/services/
COPY api/ /app/api/
COPY rag/ /app/rag/
COPY utils/ /app/utils/

# Install project dependencies via pyproject
RUN pip install --no-cache-dir -e /app

# Set Python path
ENV PYTHONPATH=/app

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD python -c "import httpx; httpx.get('http://localhost:8000/health')" || exit 1

# Run application
CMD ["uvicorn", "services.api_command.main:app", "--host", "0.0.0.0", "--port", "8000"]
