# Utils Library - Quick Reference

## Installation

```bash
pip install -r utils/requirements.txt
```

## Import Patterns

```python
# Import everything
from utils import *

# Import specific utilities
from utils import (
    retry_sync,
    retry_async,
    CircuitBreaker,
    initialize_tracer,
    validate_event,
    ServiceConfig
)
```

## Common Patterns

### 1. Retry with Exponential Backoff

```python
from utils import retry_sync, retry_async

# Sync version
@retry_sync(
    exceptions=(requests.RequestException,),
    max_attempts=4,
    base_delay=1.0,
    max_delay=30.0
)
def fetch_data(url: str) -> dict:
    response = requests.get(url)
    response.raise_for_status()
    return response.json()

# Async version
@retry_async(
    exceptions=(aiohttp.ClientError,),
    max_attempts=3,
    base_delay=0.5
)
async def fetch_data_async(url: str) -> dict:
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as response:
            response.raise_for_status()
            return await response.json()
```

### 2. Circuit Breaker

```python
from utils import CircuitBreaker

# Create circuit breaker
breaker = CircuitBreaker(
    failure_threshold=5,
    success_threshold=2,
    timeout=60.0,
    expected_exception=(requests.RequestException,)
)

# As decorator
@breaker
def call_api():
    return requests.get("https://api.example.com").json()

# As context manager
with breaker:
    result = call_api()

# Check status
metrics = breaker.get_metrics()
print(f"State: {metrics.state}, Failures: {metrics.failure_count}")
```

### 3. Combine Retry + Circuit Breaker

```python
from utils import CircuitBreaker, retry_async

breaker = CircuitBreaker(failure_threshold=5)

@breaker
@retry_async(max_attempts=3)
async def resilient_call(url: str):
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as response:
            response.raise_for_status()
            return await response.json()
```

### 4. OpenTelemetry Tracing

```python
from utils import initialize_tracer, trace_function, correlation_context

# Initialize once at startup
tracer = initialize_tracer(
    service_name="my-service",
    service_version="1.0.0",
    otlp_endpoint="http://jaeger:4317"
)

# Trace functions automatically
@trace_function(span_name="process_data")
def process_data(data: dict) -> dict:
    return transform(data)

# Manual spans
from utils import traced_operation

with traced_operation("database_query") as span:
    span.set_attribute("query", "SELECT * FROM items")
    result = db.execute(query)

# Correlation IDs
with correlation_context() as correlation_id:
    logger.info(f"Processing request {correlation_id}")
    result = process_data(data)
```

### 5. JSON Schema Validation

```python
from utils import validate_event, create_validator

# Validate single event
event = {
    "event_type": "ItemCreated",
    "id": "doc-123",
    "path": "/docs/readme.md",
    "kind": "page",
    "version": 1,
    "ts": "2025-01-15T10:30:00Z",
    "schema_version": 1
}

result = validate_event(event, "schemas/item_event.json")
if not result.is_valid:
    print(f"Validation failed: {result.error_message}")
    for error in result.errors:
        print(f"  - {error}")
else:
    print("Event is valid!")

# Create reusable validator
validate_item = create_validator("schemas/item_event.json")
result = validate_item(event)
```

### 6. Configuration Management

```python
from utils import ServiceConfig

# Load all configuration
config = ServiceConfig.from_env("api-service")

# Access nested configs
api_config = config.api
redpanda_config = config.redpanda
db_config = config.materialize

print(f"API Port: {api_config.port}")
print(f"Kafka: {redpanda_config.bootstrap_servers}")
print(f"DB: {db_config.connection_string}")

# Load individual sections
from utils import RedpandaConfig, QdrantConfig

redpanda = RedpandaConfig.from_env()
qdrant = QdrantConfig.from_env()
```

### 7. Environment Variable Parsing

```python
from utils import parse_bool, parse_int, parse_list, parse_dict

# Parse primitives
enabled = parse_bool("true")           # True
port = parse_int("8080")               # 8080
temp = parse_float("0.7")              # 0.7

# Parse collections
origins = parse_list("a,b,c")          # ["a", "b", "c"]
tags = parse_list("foo, bar, baz")     # ["foo", "bar", "baz"] (stripped)
config = parse_dict("a=1,b=2")         # {"a": "1", "b": "2"}
```

## Environment Variables

### API Service

```bash
API_HOST=0.0.0.0
API_PORT=8000
API_LOG_LEVEL=INFO
API_CORS_ORIGINS=http://localhost:3000,http://app.example.com
API_MAX_QUERY_LIMIT=100
```

### Redpanda/Kafka

```bash
REDPANDA_BOOTSTRAP_SERVERS=localhost:9092
REDPANDA_TOPIC_PREFIX=prod_
REDPANDA_CONSUMER_GROUP=my-service
REDPANDA_AUTO_OFFSET_RESET=earliest
REDPANDA_ENABLE_AUTO_COMMIT=true
```

### Materialize

```bash
MATERIALIZE_HOST=localhost
MATERIALIZE_PORT=6875
MATERIALIZE_USER=materialize
MATERIALIZE_DATABASE=materialize
MATERIALIZE_SSL_MODE=disable
```

### Qdrant

```bash
QDRANT_HOST=localhost
QDRANT_PORT=6333
QDRANT_COLLECTION_NAME=items
QDRANT_VECTOR_SIZE=768
QDRANT_DISTANCE_METRIC=Cosine
QDRANT_TIMEOUT=30.0
```

### Ollama

```bash
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL_NAME=llama2
OLLAMA_TEMPERATURE=0.7
OLLAMA_TIMEOUT=120.0
OLLAMA_MAX_CONCURRENT_REQUESTS=4
```

### Embedder

```bash
EMBEDDER_CHUNK_SIZE=512
EMBEDDER_CHUNK_OVERLAP=50
EMBEDDER_BATCH_SIZE=10
EMBEDDER_MAX_RETRIES=3
EMBEDDER_RETRY_BASE_DELAY=1.0
```

### RAG

```bash
RAG_TOP_K=5
RAG_SCORE_THRESHOLD=0.7
RAG_MAX_CONTEXT_LENGTH=2000
RAG_INCLUDE_CITATIONS=true
```

### Observability

```bash
OTEL_SERVICE_VERSION=1.0.0
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4317
OTEL_ENABLE_TRACING=true
OTEL_CONSOLE_EXPORT=false
```

## Testing

```bash
# Run all tests
pytest utils/tests/ -v

# Run with coverage
pytest utils/tests/ --cov=utils --cov-report=html

# Run specific test
pytest utils/tests/test_retry.py::TestRetrySyncDecorator::test_retries_on_exception -v
```

## Common Use Cases

### FastAPI Middleware for Correlation IDs

```python
from fastapi import FastAPI, Request
from utils import correlation_context, generate_correlation_id

app = FastAPI()

@app.middleware("http")
async def correlation_middleware(request: Request, call_next):
    correlation_id = request.headers.get("X-Request-ID") or generate_correlation_id()

    with correlation_context(correlation_id):
        response = await call_next(request)
        response.headers["X-Request-ID"] = correlation_id
        return response
```

### Kafka Consumer with Retry and Validation

```python
from kafka import KafkaConsumer
from utils import retry_sync, validate_event
import json

consumer = KafkaConsumer(
    'items',
    bootstrap_servers='localhost:9092',
    value_deserializer=lambda m: json.loads(m.decode('utf-8'))
)

@retry_sync(max_attempts=3, base_delay=1.0)
def process_event(event: dict):
    # Validate event
    result = validate_event(event, "schemas/item_event.json")
    if not result.is_valid:
        logger.error(f"Invalid event: {result.error_message}")
        return

    # Process validated event
    chunks = create_chunks(result.data)
    upsert_vectors(chunks)

for message in consumer:
    try:
        process_event(message.value)
    except Exception as e:
        logger.error(f"Failed to process event: {e}")
```

### Database Query with Circuit Breaker

```python
from utils import CircuitBreaker, retry_async
import asyncpg

db_breaker = CircuitBreaker(
    failure_threshold=5,
    timeout=30.0,
    expected_exception=(asyncpg.PostgresError,)
)

@db_breaker
@retry_async(
    exceptions=(asyncpg.PostgresError,),
    max_attempts=3
)
async def query_items(path_prefix: str):
    async with db_pool.acquire() as conn:
        return await conn.fetch(
            "SELECT * FROM items WHERE path LIKE $1",
            f"{path_prefix}%"
        )
```

### LLM Call with Concurrency Limit

```python
import asyncio
from utils import retry_async, circuit_breaker

# Limit concurrent LLM calls
llm_semaphore = asyncio.Semaphore(4)

@circuit_breaker(failure_threshold=3, timeout=60.0)
@retry_async(max_attempts=2, base_delay=2.0)
async def call_llm(prompt: str):
    async with llm_semaphore:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                "http://localhost:11434/api/generate",
                json={"model": "llama2", "prompt": prompt}
            ) as response:
                response.raise_for_status()
                return await response.json()
```

## Error Handling

### Handling Circuit Breaker Errors

```python
from utils import CircuitBreakerError

try:
    result = breaker.call(external_api_call)
except CircuitBreakerError as e:
    logger.error(f"Circuit breaker is open: {e}")
    metrics = e.metrics
    logger.error(f"State: {metrics.state}, Failures: {metrics.failure_count}")
    # Return cached result or error response
    return {"error": "Service temporarily unavailable"}
```

### Handling Validation Errors

```python
from utils import validate_event

result = validate_event(event, "schemas/item_event.json")
if not result.is_valid:
    logger.error(f"Validation failed: {result.error_message}")
    # Send to DLQ or log detailed errors
    for error in result.errors:
        logger.error(f"  - {error}")
    return
```

### Handling Configuration Errors

```python
from utils import ConfigurationError, ServiceConfig

try:
    config = ServiceConfig.from_env("my-service")
except ConfigurationError as e:
    logger.error(f"Configuration error: {e}")
    sys.exit(1)
```

## Best Practices

1. **Always validate external input**
   ```python
   result = validate_event(event, "schemas/item_event.json")
   if not result.is_valid:
       # Handle invalid event
       return
   ```

2. **Use circuit breakers for external services**
   ```python
   @db_breaker
   @retry_async(max_attempts=3)
   async def query_db(...):
       ...
   ```

3. **Propagate correlation IDs**
   ```python
   with correlation_context(request_id):
       # All logs and traces will include this ID
       ...
   ```

4. **Configure from environment**
   ```python
   config = ServiceConfig.from_env("service-name")
   # Never hardcode configuration
   ```

5. **Trace important operations**
   ```python
   @trace_function(span_name="critical_operation")
   def critical_operation(...):
       ...
   ```

## Troubleshooting

### Tests failing due to missing dependencies

```bash
pip install -r utils/requirements.txt
```

### Import errors

```bash
# Make sure you're in the project root
export PYTHONPATH="${PYTHONPATH}:/path/to/stream-lakehouse-rag"
```

### Schema validation fails

Check that:
1. Schema file exists at specified path
2. Schema is valid JSON
3. Event data matches schema structure
4. Required fields are present

### Circuit breaker stuck OPEN

Check metrics:
```python
metrics = breaker.get_metrics()
print(f"Last failure: {metrics.last_failure_time}")
print(f"Failures: {metrics.failure_count}")
```

Wait for timeout or reset manually:
```python
# Circuit breaker will auto-reset after timeout
# No manual reset method to ensure proper recovery
```
