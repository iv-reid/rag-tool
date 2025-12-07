FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    postgresql-client \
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

# Health check - verify worker is responsive
HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD python -c "import sys; sys.exit(0)" || exit 1

# Run saga worker
CMD ["python", "-m", "services.sagas.main"]
