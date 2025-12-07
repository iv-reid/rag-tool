FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy project
COPY . /app

# Normalize service package names for imports
RUN if [ -d /app/services/embedder-enhanced ]; then mv /app/services/embedder-enhanced /app/services/embedder_enhanced; fi && \
    if [ -d /app/services/rag-enhanced ]; then mv /app/services/rag-enhanced /app/services/rag_enhanced; fi

# Install project dependencies via pyproject
RUN pip install --no-cache-dir -e /app

# Set Python path
ENV PYTHONPATH=/app

# Expose port
EXPOSE 9000

# Run service
CMD ["uvicorn", "services.rag_enhanced.main:app", "--host", "0.0.0.0", "--port", "9000"]
