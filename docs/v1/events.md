# Event Schema Documentation

## Overview

Stream-Lakehouse-RAG uses Event Sourcing as a core architectural pattern. Events are immutable facts stored in Redpanda (Kafka-compatible) that represent all changes to items in the system. These events serve as the source of truth from which all read models (Materialize views, vector indexes) are derived.

## Event Types

The system supports three event types, all following a consistent schema structure:

### 1. ItemCreated

Signals the creation of a new item in the system.

**When to use**: When a new folder, page, document, or link is added to the system.

**Business rules**:
- Must be the first event for a given `id`
- Initial `version` must be `1`
- Required fields: `id`, `path`, `kind`

### 2. ItemUpdated

Signals an update to an existing item.

**When to use**: When an item's metadata or data fields change.

**Business rules**:
- Item must already exist (prior ItemCreated event)
- `version` must increment monotonically
- Must include all fields (full replacement, not partial update)

### 3. ItemDeleted

Signals deletion of an item (soft delete via event).

**When to use**: When an item should no longer appear in read models.

**Business rules**:
- Item must already exist
- `version` must increment from last event
- Deletion events are retained in the log (event sourcing)

## Event Schema

### Complete Schema Definition

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "ItemEvent",
  "description": "Event representing an item lifecycle change",
  "type": "object",
  "required": ["event_type", "id", "path", "kind", "version", "ts"],
  "properties": {
    "event_type": {
      "type": "string",
      "enum": ["ItemCreated", "ItemUpdated", "ItemDeleted"],
      "description": "Type of event"
    },
    "id": {
      "type": "string",
      "minLength": 1,
      "description": "Unique identifier for the item (immutable)"
    },
    "parent_id": {
      "type": ["string", "null"],
      "description": "ID of parent item (null for root items)"
    },
    "path": {
      "type": "string",
      "pattern": "^/",
      "description": "Full path of the item (must start with /)"
    },
    "kind": {
      "type": "string",
      "enum": ["folder", "page", "document", "link"],
      "description": "Type of item"
    },
    "metadata": {
      "type": "object",
      "description": "Item metadata (schema varies by kind)",
      "additionalProperties": true
    },
    "data": {
      "type": "object",
      "description": "Item data payload (schema varies by kind)",
      "additionalProperties": true
    },
    "version": {
      "type": "integer",
      "minimum": 1,
      "description": "Monotonically increasing version number"
    },
    "ts": {
      "type": "string",
      "format": "date-time",
      "description": "Event timestamp (ISO 8601 format)"
    }
  }
}
```

### Field Descriptions

#### Core Fields (Required)

| Field | Type | Description | Constraints |
|-------|------|-------------|-------------|
| `event_type` | string | Event type identifier | Must be one of: ItemCreated, ItemUpdated, ItemDeleted |
| `id` | string | Unique item identifier | Non-empty, immutable across events |
| `path` | string | Full item path | Must start with `/`, can change across versions |
| `kind` | string | Item type | Must be one of: folder, page, document, link |
| `version` | integer | Event version | Must be >= 1, monotonically increasing per item |
| `ts` | string | Event timestamp | ISO 8601 format (e.g., "2025-10-19T12:00:00Z") |

#### Optional Fields

| Field | Type | Description | Default |
|-------|------|-------------|---------|
| `parent_id` | string or null | Parent item ID | null (for root items) |
| `metadata` | object | Kind-specific metadata | {} |
| `data` | object | Kind-specific payload | {} |

### Kind-Specific Schemas

#### Folder

```json
{
  "kind": "folder",
  "metadata": {
    "title": "Documents",
    "description": "All documentation files"
  },
  "data": {}
}
```

**Metadata fields**:
- `title` (string, optional): Display name
- `description` (string, optional): Folder description

#### Page

```json
{
  "kind": "page",
  "metadata": {
    "title": "Getting Started",
    "lang": "en",
    "author": "John Doe",
    "tags": ["tutorial", "beginner"]
  },
  "data": {
    "body": "<h1>Welcome</h1><p>This is the content...</p>"
  }
}
```

**Metadata fields**:
- `title` (string, required): Page title
- `lang` (string, optional): ISO 639-1 language code (e.g., "en", "fr")
- `author` (string, optional): Author name
- `tags` (array, optional): List of tags

**Data fields**:
- `body` (string, required): HTML content

#### Document

```json
{
  "kind": "document",
  "metadata": {
    "title": "API Reference",
    "mime_type": "application/pdf",
    "size_bytes": 1048576
  },
  "data": {
    "url": "https://example.com/api-ref.pdf",
    "checksum": "sha256:abc123..."
  }
}
```

**Metadata fields**:
- `title` (string, required): Document title
- `mime_type` (string, optional): MIME type
- `size_bytes` (integer, optional): File size

**Data fields**:
- `url` (string, optional): Download URL
- `checksum` (string, optional): Content checksum

#### Link

```json
{
  "kind": "link",
  "metadata": {
    "title": "External Reference",
    "description": "Link to external resource"
  },
  "data": {
    "href": "https://example.com/resource",
    "target": "_blank"
  }
}
```

**Metadata fields**:
- `title` (string, required): Link title
- `description` (string, optional): Link description

**Data fields**:
- `href` (string, required): Target URL
- `target` (string, optional): Link target behavior

## Example Events

### Example 1: Creating a Root Folder

```json
{
  "event_type": "ItemCreated",
  "id": "root",
  "parent_id": null,
  "path": "/",
  "kind": "folder",
  "metadata": {
    "title": "Root"
  },
  "data": {},
  "version": 1,
  "ts": "2025-10-19T10:00:00Z"
}
```

### Example 2: Creating a Page

```json
{
  "event_type": "ItemCreated",
  "id": "getting-started",
  "parent_id": "docs",
  "path": "/content/docs/getting-started",
  "kind": "page",
  "metadata": {
    "title": "Getting Started Guide",
    "lang": "en",
    "author": "Documentation Team",
    "tags": ["tutorial", "quickstart"]
  },
  "data": {
    "body": "<h1>Getting Started</h1><p>Welcome to our platform. This guide will help you...</p>"
  },
  "version": 1,
  "ts": "2025-10-19T10:15:00Z"
}
```

### Example 3: Updating a Page

```json
{
  "event_type": "ItemUpdated",
  "id": "getting-started",
  "parent_id": "docs",
  "path": "/content/docs/getting-started",
  "kind": "page",
  "metadata": {
    "title": "Getting Started Guide (Revised)",
    "lang": "en",
    "author": "Documentation Team",
    "tags": ["tutorial", "quickstart", "updated"]
  },
  "data": {
    "body": "<h1>Getting Started</h1><p>Welcome! We've updated this guide with new content...</p>"
  },
  "version": 2,
  "ts": "2025-10-19T14:30:00Z"
}
```

### Example 4: Deleting an Item

```json
{
  "event_type": "ItemDeleted",
  "id": "old-page",
  "parent_id": "docs",
  "path": "/content/docs/old-page",
  "kind": "page",
  "metadata": {},
  "data": {},
  "version": 5,
  "ts": "2025-10-19T16:00:00Z"
}
```

## Versioning Strategy

### Version Semantics

- **Version numbers** are integers starting at 1
- Each event for an item must increment the version by exactly 1
- Version numbers are **per-item**, not global
- Out-of-order events (same version received twice) are handled by "latest wins" in materialized views

### Version-Based Idempotency

The system uses version numbers to ensure idempotent processing:

1. **Materialize Views**: The `items_latest` view uses `MAX(version)` to keep only the latest event per item
2. **Vector Store**: The embedder checks stored version before upserting chunks (skip if `stored_version >= incoming_version`)
3. **Replay Safety**: Replaying events produces the same final state due to version-based deduplication

### Handling Version Conflicts

**Scenario**: Two systems produce events for the same item simultaneously

**Resolution**:
- Both events are accepted into the log (event sourcing preserves all history)
- Read models use deterministic conflict resolution (e.g., latest timestamp wins)
- Materialize view: `MAX(version)` ensures consistency
- Applications should implement optimistic locking if needed

## Schema Validation Approach

### Producer-Side Validation (Recommended)

Validate events **before** publishing to Redpanda:

```python
import jsonschema
from datetime import datetime

# Load schema
with open('schemas/item_event.json') as f:
    schema = json.load(f)

# Validate event
event = {
    "event_type": "ItemCreated",
    "id": "my-item",
    "path": "/content/my-item",
    "kind": "page",
    "version": 1,
    "ts": datetime.utcnow().isoformat() + "Z",
    "metadata": {"title": "My Item"},
    "data": {"body": "<p>Content</p>"}
}

try:
    jsonschema.validate(event, schema)
    # Proceed to publish
except jsonschema.ValidationError as e:
    # Log validation error, reject event
    print(f"Invalid event: {e.message}")
```

### Consumer-Side Validation (Defense in Depth)

Validate events in consumers (embedder, custom processors):

```python
from embedder.domain.models import ItemEvent

try:
    # Domain model performs validation in __post_init__
    item_event = ItemEvent(
        event_type=raw_event["event_type"],
        id=raw_event["id"],
        path=raw_event["path"],
        kind=raw_event["kind"],
        version=raw_event["version"],
        ts=parse_timestamp(raw_event["ts"]),
        parent_id=raw_event.get("parent_id"),
        metadata=raw_event.get("metadata", {}),
        data=raw_event.get("data", {})
    )
except (ValueError, KeyError) as e:
    # Route to DLQ for manual inspection
    send_to_dlq(raw_event, error=str(e))
```

### Schema Evolution Guidelines

#### Backward-Compatible Changes (Safe)
- Add optional fields to `metadata` or `data`
- Add new `kind` values
- Add documentation to existing fields

#### Breaking Changes (Require Coordination)
- Remove required fields
- Change field types
- Rename fields
- Change `kind` enum values

**Migration strategy for breaking changes**:
1. Introduce new schema version (e.g., add `schema_version` field)
2. Deploy consumers that handle both old and new versions
3. Migrate producers to new schema
4. Deploy consumers that only handle new schema
5. Deprecate old schema version

## Schema Governance

### Schema Storage

Store JSON Schema definitions in the `schemas/` directory:

```
schemas/
├── item_event.json          # Main event schema
├── item_event_v2.json       # Future schema version
└── README.md                # Schema documentation
```

### Schema Registry (Future Enhancement)

For production deployments, consider using a schema registry:

- **Confluent Schema Registry**: Central schema management for Kafka
- **AWS Glue Schema Registry**: Managed schema registry for AWS
- **Apicurio Registry**: Open-source schema registry

Benefits:
- Centralized schema versioning
- Automatic compatibility checking
- Schema validation at broker level
- Consumer/producer schema evolution guarantees

## Integration with Architecture Patterns

### Event Sourcing
- Events are **immutable** and **append-only** in Redpanda
- Complete system state can be reconstructed by replaying events
- Event log serves as audit trail

### CQRS (Command Query Responsibility Segregation)
- **Write Model**: Events published to `items` topic
- **Read Models**:
  - Materialize views (`items_latest`, `pages`, `folders`)
  - Qdrant vector index (`item_chunks` collection)

### Hexagonal Architecture
- Event schema defines the **domain contract**
- Adapters transform events for specific infrastructure:
  - Materialize adapter: JSON parsing, SQL projections
  - Embedder adapter: Text extraction, chunking, embedding
  - RAG adapter: Vector search, LLM context building

## Best Practices

### For Event Producers

1. **Always validate** events against schema before publishing
2. **Include timestamps** in ISO 8601 format with UTC timezone
3. **Increment versions** correctly (fetch current max version + 1)
4. **Use meaningful IDs** (e.g., slugified titles, UUIDs)
5. **Set parent_id** to maintain hierarchy
6. **Include all fields** in updates (full replacement, not patches)

### For Event Consumers

1. **Validate events** defensively (don't trust producers)
2. **Handle missing fields** gracefully with defaults
3. **Route invalid events** to DLQ for inspection
4. **Use version numbers** for idempotency
5. **Log all validation failures** with context
6. **Support schema evolution** by handling unknown fields

### For Testing

1. **Test valid events** for all kinds
2. **Test invalid events** (missing fields, wrong types)
3. **Test version ordering** (out-of-order, duplicate versions)
4. **Test schema evolution** (add fields, maintain backward compatibility)
5. **Test edge cases** (empty strings, null values, large payloads)

## Related Documentation

- [Architecture Overview](./architecture.md) - System architecture and patterns
- [CQRS Pattern](./patterns/additional-patterns.md) - Command Query Responsibility Segregation
- [Event Sourcing Pattern](./patterns/additional-patterns.md) - Event-driven architecture
- [Testing Guide](./testing.md) - How to test event processing
- [Troubleshooting](./troubleshooting.md) - Common event-related issues

## References

- [JSON Schema Specification](https://json-schema.org/)
- [ISO 8601 Date Format](https://en.wikipedia.org/wiki/ISO_8601)
- [Event Sourcing Pattern](https://martinfowler.com/eaaDev/EventSourcing.html)
- [Kafka Event Schemas](https://docs.confluent.io/platform/current/schema-registry/index.html)

---

**Version**: 1.0.0
**Last Updated**: 2025-10-19
**Maintained By**: Documentation Team
