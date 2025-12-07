# EventBus Library

Kafka event producer and consumer wrappers for the Agency OS event-driven architecture.

## Features

- **Event Producer**: Reliable event publishing with Agency OS conventions
- **Event Consumer**: Robust event consumption with automatic deserialization
- **Dead Letter Queue (DLQ)**: Automatic error handling and retry management
- **OpenTelemetry Integration**: Full distributed tracing support
- **Structured Logging**: Contextual logging with correlation IDs
- **Type Safety**: Full type hints and dataclass configurations
- **Error Handling**: Comprehensive exception hierarchy

## Installation

```bash
pip install -e ./libs/eventbus
```

## Quick Start

### Producer

```python
from libs.eventbus import EventProducer, ProducerConfig

# Configure producer
config = ProducerConfig(
    bootstrap_servers="localhost:19092",
    client_id="my-service-producer"
)

# Create producer
producer = EventProducer(config)

# Publish event
event = {
    "event_id": "evt_123",
    "type": "account.created",
    "occurred_at": "2025-10-20T10:00:00Z",
    "aggregate": {
        "id": "acc_456",
        "type": "account"
    },
    "data": {
        "name": "Acme Corp",
        "industry": "Technology"
    }
}

producer.publish(
    topic="crm.accounts",
    event=event,
    partition_key="acc_456"  # Optional, defaults to aggregate.id
)

# Clean up
producer.close()
```

### Consumer

```python
from libs.eventbus import EventConsumer, ConsumerConfig

# Configure consumer
config = ConsumerConfig(
    bootstrap_servers="localhost:19092",
    group_id="my-service-consumer",
    topics=["crm.accounts", "crm.contacts"],
    auto_offset_reset="earliest"
)

# Create consumer
consumer = EventConsumer(config)

try:
    # Poll for events
    while True:
        events = consumer.poll(timeout_ms=1000)

        for event in events:
            print(f"Received: {event['type']} - {event['event_id']}")

            # Process event
            process_event(event)

        # Commit offsets after processing
        if events:
            consumer.commit()

except KeyboardInterrupt:
    print("Shutting down...")
finally:
    consumer.close()
```

### Event Processing with Handler

```python
from libs.eventbus import EventConsumer, ConsumerConfig

def handle_account_event(event):
    """Process account events"""
    event_type = event["type"]
    account_id = event["aggregate"]["id"]

    print(f"Processing {event_type} for account {account_id}")

    # Your business logic here
    if event_type == "account.created":
        create_account(event["data"])
    elif event_type == "account.updated":
        update_account(event["data"])

# Configure and create consumer
config = ConsumerConfig(
    bootstrap_servers="localhost:19092",
    group_id="account-service",
    topics=["crm.accounts"]
)

consumer = EventConsumer(config)

# Process events with auto-commit
consumer.process_events(
    handler=handle_account_event,
    auto_commit=True
)
```

### Dead Letter Queue (DLQ)

```python
from libs.eventbus import EventConsumer, ConsumerConfig, DLQHandler, DLQConfig

# Configure DLQ
dlq_config = DLQConfig(
    bootstrap_servers="localhost:19092",
    dlq_topic_prefix="dlq",
    max_retries=3
)

dlq_handler = DLQHandler(dlq_config)

# Configure consumer
consumer_config = ConsumerConfig(
    bootstrap_servers="localhost:19092",
    group_id="my-service",
    topics=["crm.accounts"]
)

consumer = EventConsumer(consumer_config)

# Process events with DLQ handling
try:
    events = consumer.poll()

    for event in events:
        try:
            # Process event
            process_event(event)

        except Exception as e:
            # Send to DLQ on failure
            dlq_handler.send_to_dlq(
                event=event,
                original_topic="crm.accounts",
                error=e,
                attempt_count=1,
                additional_context={"service": "my-service"}
            )

    consumer.commit()

finally:
    consumer.close()
    dlq_handler.close()
```

### DLQ Retry Handler

```python
from libs.eventbus import DLQRetryHandler, DLQConfig, EventConsumer, ConsumerConfig

# Configure retry handler
retry_config = DLQConfig(
    bootstrap_servers="localhost:19092",
    max_retries=3
)

retry_handler = DLQRetryHandler(retry_config)

# Consume from DLQ topic
dlq_consumer_config = ConsumerConfig(
    bootstrap_servers="localhost:19092",
    group_id="dlq-retry-service",
    topics=["dlq.crm.accounts"]
)

dlq_consumer = EventConsumer(dlq_consumer_config)

# Process DLQ events
try:
    events = dlq_consumer.poll()

    for dlq_event in events:
        # Check if event should be retried
        if retry_handler.dlq_handler.should_retry(dlq_event):
            # Retry the event
            retry_handler.retry_event(
                dlq_event=dlq_event,
                original_topic="crm.accounts"
            )
        else:
            # Max retries exceeded, log for manual intervention
            error_info = retry_handler.dlq_handler.get_error_info(dlq_event)
            print(f"Max retries exceeded: {error_info}")

    dlq_consumer.commit()

finally:
    dlq_consumer.close()
    retry_handler.close()
```

## Configuration

### ProducerConfig

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `bootstrap_servers` | str | "localhost:19092" | Kafka broker addresses (comma-separated) |
| `client_id` | str | "agency-os-producer" | Client identifier |
| `acks` | str | "all" | Acknowledgment level (all, 1, 0) |
| `retries` | int | 3 | Number of retries on failure |
| `max_in_flight_requests` | int | 5 | Max unacknowledged requests |
| `compression_type` | str | "snappy" | Compression algorithm |
| `batch_size` | int | 16384 | Batch size in bytes |
| `linger_ms` | int | 10 | Time to wait before sending batch |

### ConsumerConfig

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `bootstrap_servers` | str | "localhost:19092" | Kafka broker addresses (comma-separated) |
| `group_id` | str | "agency-os-consumer-group" | Consumer group ID |
| `topics` | List[str] | [] | Topics to subscribe to |
| `auto_offset_reset` | str | "earliest" | Where to start reading (earliest, latest, none) |
| `enable_auto_commit` | bool | False | Whether to auto-commit offsets |
| `max_poll_records` | int | 500 | Maximum records per poll |
| `max_poll_interval_ms` | int | 300000 | Maximum poll interval (5 min) |
| `session_timeout_ms` | int | 10000 | Session timeout (10 sec) |
| `heartbeat_interval_ms` | int | 3000 | Heartbeat interval (3 sec) |

### DLQConfig

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `dlq_topic_prefix` | str | "dlq" | Prefix for DLQ topics |
| `max_retries` | int | 3 | Maximum retry attempts |
| `include_stack_trace` | bool | True | Include stack traces in DLQ events |
| `bootstrap_servers` | str | "localhost:19092" | Kafka broker addresses |
| `client_id` | str | "agency-os-dlq-handler" | Client identifier |

## Event Format

All events follow the Agency OS event envelope format:

```json
{
  "event_id": "evt_unique_id",
  "type": "domain.entity.action",
  "occurred_at": "2025-10-20T10:00:00Z",
  "correlation_id": "req_correlation_id",
  "aggregate": {
    "id": "entity_id",
    "type": "entity_type"
  },
  "data": {
    "field1": "value1",
    "field2": "value2"
  }
}
```

## DLQ Event Format

DLQ events wrap the original event with error metadata:

```json
{
  "event_id": "evt_original_id",
  "type": "dlq.domain.entity.action",
  "occurred_at": "2025-10-20T10:05:00Z",
  "correlation_id": "req_correlation_id",
  "aggregate": {
    "id": "entity_id",
    "type": "entity_type"
  },
  "data": {
    "original_event": { ... },
    "error": {
      "error_type": "ValueError",
      "error_message": "Invalid data format",
      "stack_trace": "...",
      "attempt_count": 1,
      "max_retries": 3,
      "is_retryable": true,
      "error_details": { ... }
    },
    "dlq": {
      "original_topic": "crm.accounts",
      "dlq_timestamp": "2025-10-20T10:05:00Z",
      "dlq_reason": "processing_failed",
      "additional_context": { ... }
    },
    "original_metadata": {
      "topic": "crm.accounts",
      "partition": 0,
      "offset": 12345,
      "timestamp": 1729418400000,
      "key": "acc_456"
    }
  }
}
```

## Advanced Usage

### Manual Offset Management

```python
consumer = EventConsumer(config)

events = consumer.poll()

for event in events:
    try:
        process_event(event)

        # Commit specific offset
        metadata = event["_metadata"]
        from kafka import TopicPartition, OffsetAndMetadata

        tp = TopicPartition(metadata["topic"], metadata["partition"])
        offset = OffsetAndMetadata(metadata["offset"] + 1, "")

        consumer.commit(offsets={tp: offset})

    except Exception as e:
        # Handle error without committing
        logger.error(f"Failed to process event: {e}")
```

### Seeking to Specific Positions

```python
# Seek to beginning
consumer.seek_to_beginning()

# Seek to end
consumer.seek_to_end()
```

### Pausing and Resuming

```python
# Pause consumption
consumer.pause()

# Do some work...

# Resume consumption
consumer.resume()
```

### Subscribe to Additional Topics

```python
consumer = EventConsumer(config)

# Subscribe to more topics dynamically
consumer.subscribe(["crm.opportunities", "crm.tasks"])
```

## OpenTelemetry Integration

The library automatically creates tracing spans for:

- Event publishing (`publish_event`)
- Event consumption (`consume_event`)
- Event processing (`process_event`)
- DLQ operations (`send_to_dlq`, `retry_dlq_event`)

Traces include:
- Kafka metadata (topic, partition, offset)
- Event metadata (type, ID, aggregate ID)
- Error information (when applicable)
- Correlation IDs

## Error Handling

The library uses a comprehensive exception hierarchy from `shared.exceptions`:

- `KafkaConnectionError`: Connection failures
- `EventPublishError`: Publishing failures
- `ConsumerError`: Consumer errors
- `MessageSerializationError`: Serialization failures
- `OffsetCommitError`: Offset commit failures

All exceptions include detailed context in the `details` attribute.

## Logging

The library uses structured logging via `shared.logging_config`:

- All operations are logged with contextual information
- Correlation IDs are automatically propagated
- OpenTelemetry trace IDs are included in logs
- Log levels follow best practices (INFO for success, ERROR for failures, DEBUG for details)

Example log output:

```json
{
  "event": "event_published",
  "topic": "crm.accounts",
  "partition": 0,
  "offset": 12345,
  "event_type": "account.created",
  "event_id": "evt_123",
  "aggregate_id": "acc_456",
  "correlation_id": "req_abc",
  "trace_id": "0af7651916cd43dd8448eb211c80319c",
  "span_id": "b9c7c989f97918e1",
  "timestamp": "2025-10-20T10:00:00Z",
  "level": "info"
}
```

## Testing

The library includes comprehensive test coverage. Run tests with:

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest tests/

# Run with coverage
pytest --cov=libs.eventbus tests/
```

## Development

### Code Quality

The library uses:
- **Ruff**: Fast Python linter and formatter
- **MyPy**: Static type checking
- **Pre-commit**: Git hooks for quality checks

```bash
# Install pre-commit hooks
pre-commit install

# Run checks manually
ruff check .
mypy libs/eventbus
```

### Type Checking

All code is fully type-annotated. Run type checks with:

```bash
mypy libs/eventbus --strict
```

## Best Practices

1. **Always close resources**: Use try/finally or context managers
2. **Manual offset commits**: Disable auto-commit for at-least-once semantics
3. **Idempotency**: Design handlers to be idempotent
4. **DLQ monitoring**: Monitor DLQ topics for persistent failures
5. **Correlation IDs**: Propagate correlation IDs for distributed tracing
6. **Partition keys**: Use consistent partition keys for ordering
7. **Error handling**: Use DLQ for transient errors, alert for permanent failures

## Contributing

This library is part of the Agency OS project. Follow the project's contribution guidelines.

## License

Copyright (c) 2025 Agency OS Team
