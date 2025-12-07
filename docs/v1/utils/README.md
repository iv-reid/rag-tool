# Shared Utilities Library

A collection of reusable utilities for the Stream-Lakehouse-RAG project, designed following functional-first principles with pure functions and isolated side effects.

## Overview

This library provides battle-tested utilities for:
- **Retry Logic**: Exponential backoff with configurable parameters
- **Circuit Breaker**: Fault tolerance pattern for external service calls
- **Observability**: OpenTelemetry tracing and correlation ID management
- **Validation**: JSON Schema validation with detailed error reporting
- **Configuration**: Type-safe environment variable parsing and configuration management

## Design Principles

All utilities follow these principles:

1. **Functional-First**: Core logic implemented as pure functions
2. **Side Effect Isolation**: I/O and mutations isolated at module boundaries
3. **Type Safety**: Comprehensive type hints throughout
4. **Testability**: Easy to test with property-based tests
5. **Immutability**: Configuration and data structures are immutable
6. **Composability**: Small, focused functions that compose well

## Modules

### retry.py - Exponential Backoff Retry

Pure functions and decorators for retry logic with exponential backoff.

**Pure Functions:**
- `calculate_backoff_delay()`: Calculate delay for a given attempt
- `should_retry()`: Determine if operation should be retried

**Decorators:**
- `@retry_sync()`: Retry synchronous functions
- `@retry_async()`: Retry asynchronous functions

**Example:**
```python
from utils import retry_sync, retry_async

# Synchronous retry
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

# Asynchronous retry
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

# Pure function for custom retry logic
delay = calculate_backoff_delay(
    attempt=2,
    base_delay=1.0,
    max_delay=60.0,
    jitter=True
)
```

### circuit_breaker.py - Circuit Breaker Pattern

Thread-safe circuit breaker implementation with three states: CLOSED, OPEN, HALF_OPEN.

**Pure Functions:**
- `should_attempt_reset()`: Check if circuit should reset
- `calculate_next_state()`: Pure state machine logic

**Classes:**
- `CircuitBreaker`: Main implementation
- `CircuitBreakerConfig`: Immutable configuration
- `CircuitBreakerMetrics`: Metrics snapshot

**Example:**
```python
from utils import CircuitBreaker, circuit_breaker

# Using as decorator
breaker = CircuitBreaker(
    failure_threshold=5,
    success_threshold=2,
    timeout=60.0
)

@breaker
def call_external_service():
    response = requests.get("https://api.example.com/data")
    response.raise_for_status()
    return response.json()

# Or as context manager
with breaker:
    result = call_external_service()

# Check metrics
metrics = breaker.get_metrics()
print(f"State: {metrics.state}")
print(f"Failures: {metrics.failure_count}")
```

### observability.py - OpenTelemetry Tracing

Utilities for distributed tracing and correlation ID management.

**Pure Functions:**
- `generate_correlation_id()`: Generate unique ID
- `extract_trace_context()`: Parse W3C trace headers
- `create_span_attributes()`: Create standardized attributes

**Functions:**
- `initialize_tracer()`: Setup OpenTelemetry (side effect)
- `trace_function()`: Decorator for automatic tracing
- `trace_async_function()`: Async function tracing

**Example:**
```python
from utils import (
    initialize_tracer,
    trace_function,
    correlation_context,
    ensure_correlation_id
)

# Initialize tracing
tracer = initialize_tracer(
    service_name="api-service",
    otlp_endpoint="http://jaeger:4317"
)

# Trace a function
@trace_function(span_name="process_data")
def process_data(data: dict) -> dict:
    # Function is automatically traced
    return transform(data)

# Use correlation context
with correlation_context() as correlation_id:
    logger.info(f"Processing request {correlation_id}")
    result = process_data(data)
```

### validation.py - JSON Schema Validation

Pure validation functions with detailed error reporting.

**Pure Functions:**
- `validate_against_schema()`: Validate data against schema
- `validate_required_fields()`: Simple required field check
- `validate_field_types()`: Python type validation

**Functions:**
- `load_schema_from_file()`: Load schema (I/O)
- `validate_event()`: High-level event validation
- `create_validator()`: Factory for reusable validators

**Example:**
```python
from utils import validate_event, create_validator

# Validate an event
event = {
    "event_type": "ItemCreated",
    "id": "doc-123",
    "path": "/docs/readme.md",
    "version": 1,
    "ts": "2025-01-15T10:30:00Z"
}

result = validate_event(event, "schemas/item_event.json")
if not result.is_valid:
    print(f"Validation failed: {result.error_message}")

# Create reusable validator
validate_item = create_validator("schemas/item_event.json")
result = validate_item(event)
```

### config.py - Configuration Management

Type-safe configuration loading from environment variables.

**Pure Functions:**
- `parse_bool()`: Parse boolean from string
- `parse_int()`: Parse integer from string
- `parse_float()`: Parse float from string
- `parse_list()`: Parse list from delimited string
- `parse_dict()`: Parse key-value pairs

**Configuration Classes:**
- `RedpandaConfig`: Kafka/Redpanda settings
- `MaterializeConfig`: Database connection
- `QdrantConfig`: Vector store settings
- `OllamaConfig`: LLM service settings
- `APIConfig`: API service settings
- `RAGConfig`: RAG pipeline settings
- `ServiceConfig`: Complete service configuration

**Example:**
```python
from utils import ServiceConfig, RedpandaConfig

# Load complete service configuration
config = ServiceConfig.from_env("api-service")

# Access nested configuration
print(f"API Port: {config.api.port}")
print(f"Redpanda: {config.redpanda.bootstrap_servers}")

# Load individual sections
redpanda_config = RedpandaConfig.from_env()
```

## Installation

Install dependencies:

```bash
pip install -r utils/requirements.txt
```

## Running Tests

Run all tests:

```bash
pytest utils/tests/ -v
```

Run with coverage:

```bash
pytest utils/tests/ --cov=utils --cov-report=html
```

Run specific test file:

```bash
pytest utils/tests/test_retry.py -v
```

## Usage in Services

Import utilities in your services:

```python
# In api/app.py
from utils import (
    ServiceConfig,
    initialize_tracer,
    retry_async,
    CircuitBreaker
)

# Load configuration
config = ServiceConfig.from_env("api-service")

# Setup tracing
tracer = initialize_tracer(
    service_name=config.observability.service_name,
    otlp_endpoint=config.observability.otlp_endpoint
)

# Use circuit breaker for database calls
db_breaker = CircuitBreaker(failure_threshold=5, timeout=30.0)

@db_breaker
@retry_async(max_attempts=3)
async def query_database(query: str):
    return await db.execute(query)
```

## Schema Files

JSON schemas should be placed in `schemas/` directory:

```
schemas/
└── item_event.json      # Event schema for ItemCreated/ItemUpdated
```

Use the schema in your code:

```python
from utils import validate_event

result = validate_event(event_data, "schemas/item_event.json")
```

## Environment Variables

Configure services using environment variables. See `.env.example` for all available options.

Example configuration:

```bash
# API Configuration
API_HOST=0.0.0.0
API_PORT=8000
API_LOG_LEVEL=INFO

# Redpanda/Kafka
REDPANDA_BOOTSTRAP_SERVERS=localhost:9092
REDPANDA_CONSUMER_GROUP=api-service

# Materialize
MATERIALIZE_HOST=localhost
MATERIALIZE_PORT=6875

# Qdrant
QDRANT_HOST=localhost
QDRANT_PORT=6333
QDRANT_COLLECTION_NAME=items

# Ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL_NAME=llama2

# Observability
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4317
OTEL_ENABLE_TRACING=true
```

## Best Practices

### 1. Use Pure Functions for Business Logic

```python
# Good: Pure function
def calculate_price(quantity: int, unit_price: float) -> float:
    return quantity * unit_price

# Avoid: Side effects in business logic
def calculate_price_bad(quantity: int):
    price = quantity * get_price_from_db()  # Side effect!
    return price
```

### 2. Isolate Side Effects at Boundaries

```python
# Good: Side effects isolated
def load_and_process(file_path: str) -> Result:
    data = load_data(file_path)  # Side effect (I/O)
    return process_data(data)     # Pure function

def process_data(data: dict) -> Result:
    # Pure transformation
    return transform(data)
```

### 3. Use Retry and Circuit Breaker Together

```python
breaker = CircuitBreaker(failure_threshold=5)

@breaker
@retry_async(max_attempts=3)
async def resilient_api_call(url: str):
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as response:
            response.raise_for_status()
            return await response.json()
```

### 4. Always Validate External Input

```python
from utils import validate_event

async def handle_event(raw_event: dict):
    # Validate first
    result = validate_event(raw_event, "schemas/item_event.json")
    if not result.is_valid:
        logger.error(f"Invalid event: {result.error_message}")
        return

    # Process validated event
    await process_event(result.data)
```

### 5. Use Correlation IDs for Request Tracking

```python
from utils import correlation_context, set_correlation_id

@app.middleware("http")
async def correlation_middleware(request: Request, call_next):
    # Extract or generate correlation ID
    correlation_id = request.headers.get("X-Request-ID") or generate_correlation_id()

    with correlation_context(correlation_id):
        response = await call_next(request)
        response.headers["X-Request-ID"] = correlation_id
        return response
```

## Contributing

When adding new utilities:

1. Follow functional-first principles
2. Separate pure functions from side effects
3. Add comprehensive type hints
4. Write docstrings with examples
5. Create unit tests (aim for >90% coverage)
6. Update this README

## License

MIT License - See LICENSE file for details
