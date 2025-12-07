# Troubleshooting Guide

## Overview

This guide covers common issues, diagnostic procedures, and solutions for the Stream-Lakehouse-RAG system. Use this as your first resource when encountering problems.

## Quick Diagnostic Commands

```bash
# Check all service health
make health

# View all logs
make logs

# Check running containers
make ps

# Check resource usage
docker stats

# Test Materialize connection
make mz-test

# Check Redpanda topics
make redpanda-topics

# Check Qdrant health
make qdrant-health
```

## Service Startup Issues

### Problem: Services Won't Start

**Symptoms**:
- `docker compose up` fails
- Containers immediately exit
- Health checks never pass

**Diagnostic Steps**:

```bash
# Check Docker is running
docker ps

# Check for port conflicts
netstat -ano | findstr "8000 9000 6875 19092"  # Windows
lsof -i :8000,9000,6875,19092  # macOS/Linux

# Check Docker resources
docker system df

# View error logs
docker compose logs --tail=50
```

**Common Causes & Solutions**:

#### 1. Port Already in Use

**Error**: `Bind for 0.0.0.0:8000 failed: port is already allocated`

**Solution**:
```bash
# Find process using port (Windows)
netstat -ano | findstr ":8000"
taskkill /PID <PID> /F

# Find process using port (macOS/Linux)
lsof -ti:8000 | xargs kill -9

# Or change port in docker-compose.yml
ports:
  - "8001:8000"  # Use different external port
```

#### 2. Out of Disk Space

**Error**: `no space left on device`

**Solution**:
```bash
# Clean up Docker resources
docker system prune -a --volumes

# Remove old images
docker image prune -a

# Check disk space
df -h  # Linux/macOS
```

#### 3. Out of Memory

**Error**: `cannot allocate memory` or containers being killed

**Solution**:
```bash
# Check Docker memory limit
docker info | grep Memory

# Increase Docker memory (Docker Desktop Settings)
# Recommended: 6-8 GB

# Use lighter LLM model
docker exec -it stream-lakehouse-ollama ollama pull phi3

# Update .env
LLM=phi3
```

#### 4. Image Build Failures

**Error**: `failed to solve: failed to build`

**Solution**:
```bash
# Rebuild without cache
make build

# Or for specific service
docker compose build --no-cache api

# Check build logs
docker compose build api 2>&1 | tee build.log
```

### Problem: Services Start But Fail Health Checks

**Symptoms**:
- Containers running but marked unhealthy
- `make health` reports failures
- Services timing out

**Diagnostic Steps**:

```bash
# Check health check logs
docker inspect stream-lakehouse-api | grep -A 10 Health

# Test endpoints manually
curl http://localhost:8000/health
curl http://localhost:9000/health

# Check service logs for errors
make logs-api
make logs-rag
```

**Solutions**:

#### API Service Unhealthy

```bash
# Check Materialize connection
make mz-test

# If Materialize not ready, wait and retry
sleep 10 && make health

# Check database bootstrap
make mz-shell
# Then in SQL shell:
SHOW VIEWS;
SELECT COUNT(*) FROM items_latest;
```

#### RAG Service Unhealthy

```bash
# Check Ollama availability
curl http://localhost:11434/api/tags

# Check if model is pulled
make ollama-list

# Pull model if missing
make ollama-pull

# Check Qdrant connection
curl http://localhost:6333/healthz
```

#### Embedder Service Issues

```bash
# Check if consuming from topic
make logs-embedder

# Look for:
# - "Connected to Kafka"
# - "Processing event"
# - Error messages

# Verify Kafka connection
docker exec stream-lakehouse-embedder python -c "
from kafka import KafkaConsumer
consumer = KafkaConsumer(bootstrap_servers='redpanda:9092')
print('Connected OK')
"
```

## Connection Problems

### Problem: Cannot Connect to Materialize

**Symptoms**:
- API returns 500 errors
- Logs show `connection refused` or `connection timeout`
- SQL queries fail

**Diagnostic Steps**:

```bash
# Check Materialize is running
docker ps | grep materialize

# Check Materialize logs
docker compose logs materialize

# Test connection from host
psql -h localhost -p 6875 -U materialize -d materialize

# Test connection from container
docker exec stream-lakehouse-api psql -h materialize -p 6875 -U materialize -d materialize
```

**Solutions**:

#### Connection Refused

```bash
# Materialize not fully started yet
# Wait 30 seconds and retry
sleep 30 && make health

# Restart Materialize
docker compose restart materialize

# Check if views are created
make mz-shell
SHOW SOURCES;
SHOW VIEWS;
```

#### Connection Pool Exhausted

**Error**: `connection pool exhausted`

**Solution**:
```python
# In api/adapters/materialize_repository.py
# Increase pool size
engine = create_engine(
    connection_string,
    pool_size=20,        # Increase from 10
    max_overflow=40,     # Increase from 20
    pool_pre_ping=True
)
```

#### View Compilation Errors

**Error**: Materialize views not updating

```bash
# Check for compilation errors
make mz-shell

# In SQL shell:
SELECT * FROM mz_internal.mz_view_compilation_errors;

# If errors found, re-bootstrap
make mz-bootstrap
```

### Problem: Kafka/Redpanda Connection Issues

**Symptoms**:
- Embedder not processing events
- Producer errors when seeding
- Consumer lag increasing

**Diagnostic Steps**:

```bash
# Check Redpanda health
make redpanda-health

# Check topics exist
make redpanda-topics

# Check consumer group
docker exec stream-lakehouse-redpanda rpk group describe embedder-group

# View messages in topic
make redpanda-consume
```

**Solutions**:

#### Topic Doesn't Exist

```bash
# Create topic manually
docker exec stream-lakehouse-redpanda rpk topic create items -p 3 -r 1

# Or recreate with seed
make seed
```

#### Consumer Not Consuming

```bash
# Check consumer logs
make logs-embedder

# Look for errors:
# - "UnknownTopicOrPartitionError"
# - "NoBrokersAvailable"
# - "CommitFailedError"

# Reset consumer offset (CAUTION: reprocesses all)
docker exec stream-lakehouse-redpanda rpk group seek embedder-group --to start

# Restart embedder
docker compose restart embedder
```

#### Broker Connection Errors

**Error**: `NoBrokersAvailable` or `Connection refused`

```bash
# Check Redpanda is running
docker ps | grep redpanda

# Check internal networking
docker exec stream-lakehouse-embedder ping redpanda

# Verify broker configuration
docker exec stream-lakehouse-redpanda rpk cluster info

# Restart Redpanda
docker compose restart redpanda
sleep 10
make health
```

### Problem: Qdrant Vector Store Issues

**Symptoms**:
- Embedder errors when upserting
- RAG returns no results
- Vector search timeouts

**Diagnostic Steps**:

```bash
# Check Qdrant health
make qdrant-health

# Check collections
make qdrant-collections

# Get collection info
curl http://localhost:6333/collections/item_chunks

# Check point count
curl http://localhost:6333/collections/item_chunks | jq '.result.points_count'
```

**Solutions**:

#### Collection Doesn't Exist

```bash
# Check embedder logs for initialization
make logs-embedder | grep "Creating collection"

# Manually create collection (matches embedder config)
curl -X PUT http://localhost:6333/collections/item_chunks \
  -H 'Content-Type: application/json' \
  -d '{
    "vectors": {
      "size": 384,
      "distance": "Cosine"
    }
  }'

# Restart embedder to reprocess events
docker compose restart embedder
```

#### Slow Vector Search

**Error**: RAG queries timing out

```bash
# Check collection size
curl http://localhost:6333/collections/item_chunks | jq '.result.points_count'

# If very large (>100k), consider:
# 1. Enable payload indexing
# 2. Tune HNSW parameters
# 3. Use quantization

# Check RAG search parameters in .env
TOPK=5  # Reduce from 8
USE_RERANK=false  # Disable reranking
```

#### Memory Issues

**Error**: `out of memory` or Qdrant crashing

```bash
# Check memory usage
docker stats stream-lakehouse-qdrant

# Solutions:
# 1. Reduce vector dimension (change embedding model)
# 2. Enable quantization
# 3. Increase Docker memory
# 4. Shard collection across multiple instances
```

### Problem: Ollama LLM Connection Issues

**Symptoms**:
- RAG returns 500 errors
- "LLM unavailable" messages
- Request timeouts

**Diagnostic Steps**:

```bash
# Check Ollama health
curl http://localhost:11434/api/tags

# List installed models
make ollama-list

# Check logs
docker compose logs ollama

# Test model inference
curl http://localhost:11434/api/generate -d '{
  "model": "llama3.1",
  "prompt": "Hello"
}'
```

**Solutions**:

#### Model Not Pulled

```bash
# Pull model
make ollama-pull

# Or specific model
docker exec -it stream-lakehouse-ollama ollama pull mistral

# Update .env if using different model
LLM=mistral
```

#### Inference Timeout

**Error**: `Request timeout` after 120 seconds

```bash
# Increase timeout in .env
LLM_TIMEOUT=300  # 5 minutes

# Or use smaller/faster model
docker exec -it stream-lakehouse-ollama ollama pull phi3
LLM=phi3

# Restart RAG service
docker compose restart rag
```

#### Circuit Breaker Open

**Error**: `Circuit breaker is OPEN`

```bash
# Check RAG logs for upstream failures
make logs-rag | grep "Circuit breaker"

# Wait for circuit breaker to reset (default 60s)
sleep 60

# Or restart RAG to reset immediately
docker compose restart rag

# If persistent, check Ollama health
docker compose logs ollama
docker exec stream-lakehouse-ollama ollama list
```

## Performance Issues

### Problem: API Queries Slow

**Symptoms**:
- Response times >1 second
- Timeouts on large result sets
- High CPU on Materialize

**Diagnostic Steps**:

```bash
# Check query performance
make mz-shell

# In SQL shell:
EXPLAIN SELECT * FROM items_latest WHERE kind = 'page';

# Check materialized view freshness
SELECT * FROM mz_internal.mz_materialization_frontiers;

# Monitor resource usage
docker stats stream-lakehouse-materialize
```

**Solutions**:

#### Slow Queries

```sql
-- Add indexes if needed (Materialize automatically indexes primary keys)
-- Ensure filters use indexed columns

-- Check view definition
SHOW CREATE VIEW items_latest;

-- Reduce result set size
-- In API queries, enforce lower LIMIT
```

#### Too Much Data

```bash
# Reduce default limit in .env or code
# api/domain/models.py
limit: int = 100  # Reduce from 200

# Add pagination
# Implement offset-based or cursor-based pagination
```

#### Materialize Resource Limits

```yaml
# docker-compose.yml
materialize:
  deploy:
    resources:
      limits:
        memory: 4G  # Increase if needed
        cpus: '2.0'
```

### Problem: Embedder Lagging

**Symptoms**:
- High consumer lag
- Events taking long to appear in Qdrant
- Embedder CPU/memory high

**Diagnostic Steps**:

```bash
# Check consumer lag
docker exec stream-lakehouse-redpanda rpk group describe embedder-group

# Check embedder logs
make logs-embedder

# Look for:
# - Processing rate (events/sec)
# - Batch sizes
# - Error rates
```

**Solutions**:

#### High Lag

```bash
# Increase batch size in embedder
# Set in environment or code
BATCH_SIZE=64  # Increase from 32

# Scale embedder horizontally
docker compose up -d --scale embedder=3

# Use faster embedding model
# Change in .env
EMB_MODEL=sentence-transformers/all-MiniLM-L6-v2  # Already fast
# Or use distilbert-based models
```

#### Slow Vector Upserts

```bash
# Batch upserts instead of single points
# (Already implemented in worker.py)

# Check Qdrant performance
docker stats stream-lakehouse-qdrant

# Tune Qdrant indexing threshold
# Only index after N points inserted
```

#### Memory Leaks

```bash
# Check memory growth
docker stats stream-lakehouse-embedder

# Restart embedder periodically (temp fix)
docker compose restart embedder

# Check for unclosed connections in code
# Ensure proper cleanup in worker loop
```

### Problem: RAG Queries Slow

**Symptoms**:
- RAG response time >10 seconds
- LLM generation timeouts
- High LLM concurrency

**Diagnostic Steps**:

```bash
# Check RAG logs for timing
make logs-rag | grep "duration"

# Check LLM response time
time curl http://localhost:11434/api/generate -d '{
  "model": "llama3.1",
  "prompt": "Hello",
  "stream": false
}'

# Check concurrent requests
docker stats stream-lakehouse-ollama
```

**Solutions**:

#### Slow LLM Inference

```bash
# Use smaller model
docker exec -it stream-lakehouse-ollama ollama pull phi3
LLM=phi3

# Reduce context size
TOPK=5  # Fewer chunks
MAX_CONTEXT_LENGTH=2048  # Shorter context

# Enable GPU (if available)
# Update docker-compose.yml
ollama:
  deploy:
    resources:
      reservations:
        devices:
          - driver: nvidia
            count: 1
            capabilities: [gpu]
```

#### Too Many Concurrent Requests

```bash
# Reduce concurrency limit
MAX_CONCURRENT_LLM=3  # Reduce from 5

# Add request queuing/rate limiting
# Implement at API gateway or in RAG service
```

#### Slow Vector Search

```bash
# Reduce TOPK
TOPK=5

# Disable reranking
USE_RERANK=false

# Add better filters to reduce search space
# Filter by kind, lang before vector search
```

## Data Issues

### Problem: Events Not Appearing in Views

**Symptoms**:
- Events published but not in `items_latest`
- API returns empty results
- Old data still showing

**Diagnostic Steps**:

```bash
# Check Redpanda has events
make redpanda-consume

# Check Materialize source
make mz-shell

# In SQL shell:
SELECT COUNT(*) FROM items_source;  -- Raw Kafka source
SELECT COUNT(*) FROM items_parsed;   -- Parsed events
SELECT COUNT(*) FROM items_latest;   -- Latest per item

# Check for errors
SELECT * FROM mz_internal.mz_source_errors LIMIT 10;
```

**Solutions**:

#### Events Not in Source

```bash
# Materialize not reading from Kafka
# Check source definition
make mz-shell
SHOW CREATE SOURCE items_source;

# Verify Kafka connection
# Should match Redpanda broker

# Re-create source if needed
DROP SOURCE IF EXISTS items_source CASCADE;
# Then re-run bootstrap
make mz-bootstrap
```

#### JSON Parsing Errors

```sql
-- Check for parse errors
SELECT * FROM mz_internal.mz_source_errors;

-- Common causes:
-- 1. Invalid JSON
-- 2. Missing required fields
-- 3. Wrong data types

-- Validate events before publishing
```

#### View Not Updating

```sql
-- Check view definition
SHOW CREATE VIEW items_latest;

-- Verify row-level deduplication logic
SELECT id, version, COUNT(*)
FROM items_parsed
GROUP BY id, version
HAVING COUNT(*) > 1;

-- If duplicates, ensure version handling is correct
```

### Problem: Vector Search Returns No Results

**Symptoms**:
- RAG always returns empty sources
- Qdrant shows 0 points
- Embedder processed events but no vectors

**Diagnostic Steps**:

```bash
# Check Qdrant point count
curl http://localhost:6333/collections/item_chunks | jq '.result.points_count'

# Check embedder logs
make logs-embedder | grep "upsert"

# Test vector search manually
curl -X POST http://localhost:6333/collections/item_chunks/points/search \
  -H 'Content-Type: application/json' \
  -d '{
    "vector": [0.1, 0.2, ...],  # 384 dimensions
    "limit": 5
  }'
```

**Solutions**:

#### No Vectors in Qdrant

```bash
# Embedder failed to process
# Check for errors
make logs-embedder | grep -i error

# Common causes:
# 1. Embedding model not loaded
# 2. Empty/invalid text
# 3. Connection errors

# Trigger reprocessing
make rebuild-vectors
```

#### Wrong Vector Dimensions

**Error**: `dimension mismatch`

```bash
# Check collection config
curl http://localhost:6333/collections/item_chunks

# Should match embedding model
# sentence-transformers/all-MiniLM-L6-v2 = 384 dimensions

# If mismatch, recreate collection
curl -X DELETE http://localhost:6333/collections/item_chunks
docker compose restart embedder
```

#### Filters Too Restrictive

```bash
# RAG filters might exclude all results
# Check filter parameters
curl -X POST http://localhost:9000/ask \
  -H 'Content-Type: application/json' \
  -d '{
    "qtext": "test query",
    "kind": "page",  # Try without filters
    "lang": "en"
  }'

# Check what's in Qdrant
curl http://localhost:6333/collections/item_chunks/points/scroll \
  -d '{"limit": 10}'
```

## Debug Procedures

### Debugging Event Flow

**Trace event from production to consumption**:

```bash
# 1. Publish event
EVENT_ID="debug-$(date +%s)"
make seed  # Or custom event

# 2. Verify in Redpanda
make redpanda-consume | grep "$EVENT_ID"

# 3. Check Materialize ingestion
make mz-shell
SELECT * FROM items_parsed WHERE id = 'debug-...';
SELECT * FROM items_latest WHERE id = 'debug-...';

# 4. Check embedder processing
make logs-embedder | grep "$EVENT_ID"

# 5. Verify in Qdrant
curl -X POST http://localhost:6333/collections/item_chunks/points/scroll \
  -d '{"filter": {"must": [{"key": "item_id", "match": {"value": "debug-..."}}]}, "limit": 10}'

# 6. Test RAG retrieval
curl -X POST http://localhost:9000/ask \
  -d '{"qtext": "test query matching event content"}'
```

### Debugging Service-to-Service Communication

```bash
# Check network connectivity
docker exec stream-lakehouse-api ping materialize
docker exec stream-lakehouse-embedder ping redpanda
docker exec stream-lakehouse-rag ping qdrant
docker exec stream-lakehouse-rag ping ollama

# Check DNS resolution
docker exec stream-lakehouse-api nslookup materialize
docker exec stream-lakehouse-rag nslookup ollama

# Check port availability
docker exec stream-lakehouse-api nc -zv materialize 6875
docker exec stream-lakehouse-rag nc -zv ollama 11434
```

### Debugging with Container Shell

```bash
# Access container shell
docker exec -it stream-lakehouse-api bash

# Inside container:
# Check environment
env | grep -E 'DATABASE|KAFKA|QDRANT|OLLAMA'

# Test connections
python -c "
import psycopg2
conn = psycopg2.connect('postgresql://materialize@materialize:6875/materialize')
print('Connected to Materialize')
"

# Check logs
tail -f /var/log/app.log

# Check process
ps aux

# Check network
netstat -tlnp
```

## Log Interpretation

### API Service Logs

**Normal operation**:
```
INFO: Started server on 0.0.0.0:8000
INFO: GET /health - 200 OK - 2ms
INFO: GET /items?kind=page - 200 OK - 45ms
```

**Errors to watch**:
```
ERROR: Database connection failed: connection refused
  → Materialize not ready or network issue

ERROR: Query timeout after 30s
  → Slow query, check Materialize performance

WARNING: Connection pool exhausted
  → Too many concurrent requests or slow queries
```

### Embedder Service Logs

**Normal operation**:
```
INFO: Connected to Kafka at redpanda:9092
INFO: Subscribed to topic: items
INFO: Processing event id=page-1 version=1
INFO: Created 5 chunks for item page-1
INFO: Upserted 5 vectors to Qdrant
INFO: Committed offset 42
```

**Errors to watch**:
```
ERROR: Failed to embed chunk: Model not loaded
  → Embedding model initialization failed

ERROR: Qdrant upsert failed: connection timeout
  → Qdrant slow or unavailable

WARNING: Sending to DLQ: Invalid event schema
  → Schema validation failure

ERROR: Kafka commit failed: Rebalance in progress
  → Consumer group rebalancing, transient
```

### RAG Service Logs

**Normal operation**:
```
INFO: Started server on 0.0.0.0:9000
INFO: POST /ask - 200 OK - 3.2s
INFO: Vector search found 8 chunks in 120ms
INFO: LLM generation completed in 2.8s
```

**Errors to watch**:
```
ERROR: Circuit breaker OPEN for ollama_client
  → Too many LLM failures, circuit breaker triggered

ERROR: Vector search timeout after 5s
  → Qdrant overloaded or query too complex

WARNING: No sources found for query
  → Query doesn't match any vectors (may be valid)

ERROR: LLM request timeout after 120s
  → Model too slow, increase timeout or use smaller model
```

### Materialize Logs

**Normal operation**:
```
INFO: Listening on 0.0.0.0:6875
INFO: Source items_source starting
INFO: Materialized view items_latest created
```

**Errors to watch**:
```
ERROR: Failed to parse JSON in source
  → Invalid JSON in Kafka event

ERROR: View compilation failed: column not found
  → View definition error, re-bootstrap needed

WARN: High memory usage: 3.8GB
  → Consider increasing memory limit
```

## Emergency Recovery Procedures

### Complete System Reset

**WARNING**: This deletes all data!

```bash
# Stop all services
make down

# Remove all volumes
docker volume rm $(docker volume ls -q | grep stream-lakehouse)

# Or use make target
make clean-volumes

# Start fresh
make up
make ollama-pull
make mz-bootstrap
make seed-all
```

### Rebuild Vector Index

**Scenario**: Qdrant corrupted or embedding model changed

```bash
# Clear Qdrant collection
curl -X DELETE http://localhost:6333/collections/item_chunks

# Restart embedder (will recreate collection)
docker compose restart embedder

# Replay events from beginning
make rebuild-vectors

# Or manual replay
docker exec stream-lakehouse-redpanda rpk topic consume items --offset start | \
  docker exec -i stream-lakehouse-embedder python -m replay_tool
```

### Recover from DLQ

**Scenario**: Many events failed processing, now in DLQ

```bash
# Inspect DLQ
make redpanda-consume-dlq

# Fix root cause (e.g., schema issue, service config)
# Then replay DLQ

# Create replay script
cat > replay_dlq.py <<EOF
from kafka import KafkaConsumer, KafkaProducer

consumer = KafkaConsumer('items-dlq', bootstrap_servers='redpanda:9092')
producer = KafkaProducer(bootstrap_servers='redpanda:9092')

for msg in consumer:
    # Re-publish to main topic
    producer.send('items', value=msg.value)

producer.flush()
EOF

# Execute
docker cp replay_dlq.py stream-lakehouse-embedder:/tmp/
docker exec stream-lakehouse-embedder python /tmp/replay_dlq.py
```

## Getting Help

### Information to Collect

When asking for help, provide:

1. **Environment**:
   ```bash
   docker --version
   docker compose --version
   make ps
   ```

2. **Logs**:
   ```bash
   make logs > logs.txt
   ```

3. **Configuration**:
   ```bash
   cat .env | grep -v PASSWORD
   ```

4. **Error reproduction**:
   - Exact command that failed
   - Error message
   - Expected vs actual behavior

5. **System state**:
   ```bash
   make health
   docker stats --no-stream
   ```

### Related Documentation

- [Architecture](./architecture.md) - Understand system design
- [Events](./events.md) - Event schema details
- [Testing](./testing.md) - Test procedures
- [Ops & Reliability](./patterns/ops-and-reliability.md) - Operational patterns
- [README](../README.md) - Setup and configuration

---

**Version**: 1.0.0
**Last Updated**: 2025-10-19
**Maintained By**: Documentation Team
