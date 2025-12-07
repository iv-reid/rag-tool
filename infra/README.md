# Stream Lakehouse Observability Stack

This directory contains the configuration for the Agency OS observability stack, which provides comprehensive monitoring, metrics, and logging for the Stream Lakehouse RAG platform.

## Components

### 1. Prometheus (Port 9090)
- **Purpose**: Metrics collection and time-series database
- **Image**: `prom/prometheus:v2.48.0`
- **Configuration**: `prometheus/prometheus.yml`
- **Features**:
  - Scrapes metrics from all services (API, RAG, Embedder, Redpanda, Qdrant)
  - 30-day data retention
  - 15-second scrape interval for most services
  - Pre-configured service discovery

### 2. Grafana (Port 3001)
- **Purpose**: Metrics visualization and dashboarding
- **Image**: `grafana/grafana:11.0.0`
- **Configuration**:
  - Datasources: `grafana/datasources/datasources.yml`
  - Dashboards: `grafana/dashboards/dashboard.yml`
- **Default Credentials**: admin/admin (change in production)
- **Features**:
  - Pre-configured Prometheus datasource
  - Pre-configured Loki datasource for logs
  - TraceQL editor enabled for distributed tracing
  - Persistent dashboard storage

### 3. Loki (Port 3100)
- **Purpose**: Log aggregation and storage
- **Image**: `grafana/loki:3.0.0`
- **Configuration**: `loki/loki-config.yml`
- **Features**:
  - TSDB schema for efficient log storage
  - 168-hour (7 days) log retention
  - Compressed storage with chunking
  - Query parallelism for fast searches

### 4. Promtail
- **Purpose**: Log collection agent
- **Image**: `grafana/promtail:3.0.0`
- **Configuration**: `loki/promtail-config.yml`
- **Features**:
  - Automatic Docker container log collection
  - Service label extraction from Docker Compose
  - Real-time log shipping to Loki
  - Position tracking for log continuation

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Application Services                     │
│  (API, RAG, Embedder, Redpanda, Qdrant, Materialize)       │
└──────────────┬────────────────────────┬─────────────────────┘
               │                        │
               │ Metrics               │ Logs
               ▼                        ▼
         ┌──────────┐            ┌──────────┐
         │Prometheus│            │ Promtail │
         │  :9090   │            │          │
         └─────┬────┘            └────┬─────┘
               │                      │
               │                      ▼
               │                 ┌─────────┐
               │                 │  Loki   │
               │                 │  :3100  │
               │                 └────┬────┘
               │                      │
               └──────────┬───────────┘
                          ▼
                    ┌──────────┐
                    │ Grafana  │
                    │  :3001   │
                    └──────────┘
```

## Quick Start

### 1. Start the Observability Stack

```bash
# Start all services including observability
docker compose up -d

# Or start only observability services
docker compose up -d prometheus grafana loki promtail
```

### 2. Access the Dashboards

- **Grafana**: http://localhost:3001
  - Username: admin
  - Password: admin (change on first login)

- **Prometheus**: http://localhost:9090
  - Direct access to metrics and PromQL queries

- **Loki**: http://localhost:3100
  - API endpoint (used by Grafana)

### 3. Verify Health

```bash
# Check Prometheus health
curl http://localhost:9090/-/healthy

# Check Loki health
curl http://localhost:3100/ready

# Check Grafana health
curl http://localhost:3001/api/health
```

## Monitored Services

### Metrics Endpoints

All services expose Prometheus-compatible metrics:

- **API Service** (`api:8000/metrics`)
  - HTTP request rates, latencies, errors
  - Database connection pool stats
  - Python runtime metrics

- **RAG Service** (`rag:9000/metrics`)
  - Query processing times
  - Vector search performance
  - LLM generation metrics
  - Qdrant interaction stats

- **Embedder Service** (`embedder:8001/metrics`)
  - Kafka consumer lag
  - Embedding generation rate
  - Batch processing stats
  - Error rates and DLQ metrics

- **Redpanda** (`redpanda:9644/metrics`)
  - Topic throughput
  - Partition stats
  - Consumer group lag

- **Qdrant** (`qdrant:6333/metrics`)
  - Collection sizes
  - Search latencies
  - Memory usage

### Log Collection

Promtail automatically collects logs from all Docker containers in the project:

- Container stdout/stderr streams
- Structured JSON logs
- Automatic service labeling
- Log level detection

## Grafana Datasources

### Prometheus Datasource
- **URL**: http://prometheus:9090
- **Type**: Metrics
- **Query Language**: PromQL
- **Default**: Yes

### Loki Datasource
- **URL**: http://loki:3100
- **Type**: Logs
- **Query Language**: LogQL
- **Features**: Derived fields for trace correlation

## Creating Custom Dashboards

1. Access Grafana at http://localhost:3001
2. Navigate to Dashboards → New Dashboard
3. Add panels with PromQL queries for metrics
4. Add log panels with LogQL queries
5. Save dashboard (will persist in `grafana_data` volume)

### Example PromQL Queries

```promql
# API request rate per second
rate(http_requests_total{service="api"}[5m])

# RAG service P95 latency
histogram_quantile(0.95, rate(http_request_duration_seconds_bucket{service="rag"}[5m]))

# Embedder Kafka consumer lag
kafka_consumer_lag{service="embedder"}

# Redpanda topic message rate
rate(redpanda_kafka_records_produced_total[1m])
```

### Example LogQL Queries

```logql
# All logs from API service
{service="api"}

# Error logs across all services
{project="stream-lakehouse-rag"} |= "ERROR"

# RAG service query logs
{service="rag"} |= "query"

# Logs with specific trace ID
{project="stream-lakehouse-rag"} |= "trace_id=abc123"
```

## Data Retention

- **Prometheus**: 30 days (configurable via `--storage.tsdb.retention.time`)
- **Loki**: 168 hours / 7 days (configurable in `loki-config.yml`)
- **Grafana**: Indefinite (dashboard configs persist in volume)

## Volume Management

All data is persisted in Docker volumes:

```bash
# List observability volumes
docker volume ls | grep stream-lakehouse

# Backup Grafana dashboards
docker run --rm -v stream-lakehouse-grafana-data:/data -v $(pwd):/backup alpine tar czf /backup/grafana-backup.tar.gz /data

# Backup Prometheus data
docker run --rm -v stream-lakehouse-prometheus-data:/data -v $(pwd):/backup alpine tar czf /backup/prometheus-backup.tar.gz /data
```

## Troubleshooting

### Prometheus Not Scraping Metrics

```bash
# Check Prometheus targets
curl http://localhost:9090/api/v1/targets

# Check service health
docker compose ps
```

### Loki Not Receiving Logs

```bash
# Check Promtail status
docker logs stream-lakehouse-promtail

# Verify Loki is reachable
curl http://localhost:3100/ready
```

### Grafana Datasource Issues

1. Navigate to Configuration → Data Sources
2. Test the datasource connection
3. Check network connectivity between containers
4. Verify services are on `lakehouse-net` network

## Security Considerations

### Production Deployment

1. **Change Default Passwords**
   ```bash
   # Set via environment variables
   export GRAFANA_ADMIN_PASSWORD="your-secure-password"
   ```

2. **Enable Authentication**
   - Configure Prometheus basic auth
   - Enable Loki authentication
   - Use Grafana OAuth/LDAP integration

3. **Network Security**
   - Use reverse proxy (nginx/traefik)
   - Enable TLS/HTTPS
   - Restrict port exposure

4. **Data Security**
   - Encrypt volumes at rest
   - Regular backups
   - Access control policies

## Configuration Files

### Directory Structure

```
infra/
├── prometheus/
│   └── prometheus.yml          # Prometheus scrape config
├── grafana/
│   ├── datasources/
│   │   └── datasources.yml     # Pre-configured datasources
│   └── dashboards/
│       └── dashboard.yml       # Dashboard provisioning
└── loki/
    ├── loki-config.yml         # Loki storage and limits
    └── promtail-config.yml     # Log collection config
```

## Scaling Considerations

### High-Volume Environments

1. **Prometheus**
   - Use remote write to long-term storage (Thanos, Cortex)
   - Implement recording rules for expensive queries
   - Shard by service or namespace

2. **Loki**
   - Switch to distributed mode
   - Use object storage (S3, GCS) for chunks
   - Configure retention policies per stream

3. **Grafana**
   - Use Grafana Enterprise for RBAC
   - Implement dashboard folders and permissions
   - Configure query caching

## Additional Resources

- [Prometheus Documentation](https://prometheus.io/docs/)
- [Grafana Documentation](https://grafana.com/docs/)
- [Loki Documentation](https://grafana.com/docs/loki/)
- [Promtail Configuration](https://grafana.com/docs/loki/latest/clients/promtail/)

## Support

For issues or questions:
1. Check service logs: `docker compose logs <service-name>`
2. Review health endpoints
3. Consult service-specific documentation
4. File an issue in the project repository
