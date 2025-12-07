# Observability Stack Architecture

## Overview

The Agency OS observability stack provides comprehensive monitoring, metrics collection, and log aggregation for the Stream Lakehouse RAG platform.

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          APPLICATION LAYER                                   │
├─────────────────┬────────────────┬────────────────┬──────────────────────────┤
│   API Service   │  RAG Service   │    Embedder    │   Infrastructure         │
│   Port: 8000    │  Port: 9000    │   Port: 8001   │  (Redpanda, Qdrant, etc) │
│                 │                │                │                          │
│  /metrics       │  /metrics      │  /metrics      │  /metrics endpoints      │
│  /health        │  /health       │  Health checks │  Port: 9644, 6333, etc   │
└────────┬────────┴────────┬───────┴────────┬───────┴──────────┬───────────────┘
         │                 │                │                  │
         │                 │                │                  │
         ▼ Metrics         ▼ Metrics        ▼ Metrics          ▼ Metrics
┌────────────────────────────────────────────────────────────────────────────┐
│                            PROMETHEUS                                       │
│                          Port: 9090                                         │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────┐              │
│  │  Scrape Configs:                                         │              │
│  │  • api:8000/metrics        (10s interval)                │              │
│  │  • rag:9000/metrics        (10s interval)                │              │
│  │  • embedder:8001/metrics   (15s interval)                │              │
│  │  • redpanda:9644/metrics   (30s interval)                │              │
│  │  • qdrant:6333/metrics     (30s interval)                │              │
│  │  • prometheus:9090         (self-monitoring)             │              │
│  │  • grafana:3001/metrics    (30s interval)                │              │
│  │  • loki:3100/metrics       (30s interval)                │              │
│  └──────────────────────────────────────────────────────────┘              │
│                                                                             │
│  Storage: TSDB (30-day retention)                                          │
└─────────────────────────────────────┬───────────────────────────────────────┘
                                      │
                                      │ PromQL Queries
                                      ▼
         ┌────────────────────────────────────────────────────┐
         │                                                    │
         │                  GRAFANA                           │
         │                Port: 3001                          │
         │                                                    │
         │  ┌──────────────────────────────────────────┐     │
         │  │  Datasources:                            │     │
         │  │  • Prometheus (metrics)    - default     │     │
         │  │  • Loki (logs)                           │     │
         │  └──────────────────────────────────────────┘     │
         │                                                    │
         │  Features:                                         │
         │  • Dashboards                                      │
         │  • Alerting                                        │
         │  • Explore (metrics + logs)                        │
         │  • Annotations                                     │
         │                                                    │
         └────────────────────────────────────────────────────┘
                                      ▲
                                      │ LogQL Queries
                                      │
┌─────────────────────────────────────┴───────────────────────────────────────┐
│                              LOKI                                            │
│                           Port: 3100                                         │
│                                                                              │
│  Storage: TSDB + Filesystem                                                 │
│  Retention: 168h (7 days)                                                   │
│  Schema: v13                                                                │
└──────────────────────────────────────────────────────────────────────────────┘
                                      ▲
                                      │ Log Push
                                      │
┌─────────────────────────────────────┴───────────────────────────────────────┐
│                            PROMTAIL                                          │
│                          Port: 9080                                          │
│                                                                              │
│  ┌────────────────────────────────────────────────────────┐                │
│  │  Log Sources:                                          │                │
│  │  • Docker socket (/var/run/docker.sock)                │                │
│  │  • Container logs (/var/lib/docker/containers)         │                │
│  │                                                         │                │
│  │  Label Extraction:                                     │                │
│  │  • container name                                      │                │
│  │  • service name (from compose labels)                  │                │
│  │  • project name                                        │                │
│  │  • stream (stdout/stderr)                              │                │
│  └────────────────────────────────────────────────────────┘                │
└──────────────────────────────────────────────────────────────────────────────┘
                                      ▲
                                      │ Container Logs
                                      │
         ┌────────────────────────────┴────────────────────────────┐
         │                  Docker Runtime                         │
         │                                                          │
         │  All containers in stream-lakehouse-rag project         │
         │  stdout/stderr → JSON logs                              │
         └──────────────────────────────────────────────────────────┘
```

## Data Flow

### Metrics Flow
1. **Application Services** expose `/metrics` endpoints (Prometheus format)
2. **Prometheus** scrapes these endpoints at configured intervals (10-30s)
3. **Prometheus** stores metrics in TSDB with 30-day retention
4. **Grafana** queries Prometheus using PromQL
5. **Users** view metrics in Grafana dashboards

### Logs Flow
1. **Application Services** write logs to stdout/stderr
2. **Docker** captures logs as JSON files
3. **Promtail** reads Docker logs and extracts labels
4. **Promtail** pushes logs to Loki in real-time
5. **Loki** stores logs with TSDB indexing (7-day retention)
6. **Grafana** queries Loki using LogQL
7. **Users** explore logs in Grafana

## Network Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                    lakehouse-net (bridge)                         │
│                                                                   │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐        │
│  │   API    │  │   RAG    │  │ Embedder │  │ Redpanda │        │
│  │  :8000   │  │  :9000   │  │  :8001   │  │  :9092   │        │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘        │
│                                                                   │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐        │
│  │Prometheus│  │ Grafana  │  │   Loki   │  │ Promtail │        │
│  │  :9090   │  │  :3001   │  │  :3100   │  │  :9080   │        │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘        │
│                                                                   │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐                      │
│  │ Materialize│ │  Qdrant  │  │  Ollama  │                      │
│  │  :6875   │  │  :6333   │  │  :11434  │                      │
│  └──────────┘  └──────────┘  └──────────┘                      │
└──────────────────────────────────────────────────────────────────┘
```

All services communicate over the `lakehouse-net` bridge network, allowing service discovery by container name.

## Port Mapping

| Service | Internal Port | External Port | Purpose |
|---------|--------------|---------------|---------|
| API | 8000 | 8000 | REST API |
| RAG | 9000 | 9000 | RAG queries |
| Embedder | 8001 | - | Metrics only (internal) |
| Redpanda | 9092 | 19092 | Kafka |
| Redpanda Console | 8080 | 8080 | Web UI |
| Materialize | 6875 | 6875 | SQL |
| Qdrant | 6333 | 6333 | Vector DB |
| Ollama | 11434 | 11434 | LLM API |
| **Prometheus** | **9090** | **9090** | **Metrics UI** |
| **Grafana** | **3001** | **3001** | **Dashboards** |
| **Loki** | **3100** | **3100** | **Log API** |
| Promtail | 9080 | - | Internal only |

## Storage Architecture

### Volumes

```
stream-lakehouse-prometheus-data
├── data/              # Time-series metrics
└── wal/               # Write-ahead log

stream-lakehouse-grafana-data
├── grafana.db         # Grafana settings
├── dashboards/        # User dashboards
└── plugins/           # Installed plugins

stream-lakehouse-loki-data
├── chunks/            # Log chunks
├── index/             # TSDB index
└── wal/               # Write-ahead log

stream-lakehouse-promtail-positions
└── positions.yaml     # Last read positions
```

### Retention Policies

- **Prometheus**: 30 days (configurable)
- **Loki**: 7 days (configurable)
- **Grafana**: Indefinite (dashboard configs)
- **Promtail**: Position tracking only

## Service Dependencies

```
grafana
  ├─ depends_on: prometheus (healthy)
  └─ depends_on: loki (healthy)

promtail
  └─ depends_on: loki (healthy)

prometheus
  └─ (no dependencies)

loki
  └─ (no dependencies)
```

## Health Checks

All observability services implement health checks:

```yaml
prometheus:
  healthcheck: GET http://localhost:9090/-/healthy
  interval: 15s

grafana:
  healthcheck: GET http://localhost:3001/api/health
  interval: 15s

loki:
  healthcheck: GET http://localhost:3100/ready
  interval: 15s

promtail:
  healthcheck: GET http://localhost:9080/ready
  interval: 15s
```

## Scaling Considerations

### Current Setup (Single Node)
- Suitable for development and small production
- All services run on same host
- Shared network and volumes

### Production Scaling Options

1. **Prometheus**
   - Remote write to Thanos/Cortex
   - Federation for multi-cluster
   - Recording rules for aggregation

2. **Loki**
   - Distributed mode (querier, ingester, distributor)
   - Object storage backend (S3, GCS)
   - Separate read/write paths

3. **Grafana**
   - Multiple instances behind load balancer
   - Shared database (PostgreSQL)
   - LDAP/OAuth authentication

## Security

### Default Configuration
- Grafana: admin/admin (change immediately)
- No authentication on Prometheus/Loki (internal only)
- Services isolated on private network

### Production Hardening
1. Enable authentication on all services
2. Use TLS/HTTPS with valid certificates
3. Implement RBAC in Grafana
4. Use secrets management (Vault, etc.)
5. Enable audit logging
6. Restrict network access with firewall rules

## Monitoring the Monitors

The observability stack monitors itself:

- **Prometheus** scrapes its own metrics
- **Grafana** exposes metrics scraped by Prometheus
- **Loki** exposes metrics scraped by Prometheus
- **Promtail** logs collected by itself

This ensures visibility into the health of the monitoring infrastructure.

## Integration Points

### Application Services
- Implement `/metrics` endpoint (Prometheus format)
- Implement `/health` endpoint (for Docker health checks)
- Log to stdout/stderr in JSON format
- Include trace IDs in logs for correlation

### External Systems
- Alertmanager (future): Alert routing and notifications
- Tempo (future): Distributed tracing
- External log storage (future): Long-term retention
- External metrics storage (future): Cortex/Thanos

## Performance Characteristics

### Resource Usage (Typical)
- **Prometheus**: 1-2 GB RAM, 10-20 GB disk
- **Grafana**: 512 MB RAM, 1 GB disk
- **Loki**: 512 MB - 1 GB RAM, 10-50 GB disk
- **Promtail**: 128 MB RAM, minimal disk

### Query Performance
- **Prometheus**: Sub-second for most queries
- **Loki**: 1-5 seconds for log queries
- **Grafana**: Depends on data source and query complexity

## Backup and Recovery

### Critical Data
1. **Grafana Dashboards**: `/var/lib/grafana`
2. **Prometheus Data**: `/prometheus` (can be rebuilt from scrapes)
3. **Loki Data**: `/tmp/loki` (logs should be in application layer)

### Backup Strategy
```bash
# Backup Grafana (most important)
docker run --rm -v stream-lakehouse-grafana-data:/data -v $(pwd):/backup alpine \
  tar czf /backup/grafana-$(date +%Y%m%d).tar.gz /data

# Export Grafana dashboards via API
curl -u admin:admin http://localhost:3001/api/search | \
  jq -r '.[] | .uid' | \
  xargs -I{} curl -u admin:admin http://localhost:3001/api/dashboards/uid/{} > dashboards.json
```

## Future Enhancements

1. **Distributed Tracing**: Add Tempo for trace collection
2. **Alerting**: Configure Alertmanager for notifications
3. **Log Analytics**: Implement log-based metrics and alerts
4. **Custom Dashboards**: Create service-specific dashboards
5. **Long-term Storage**: Remote write for metrics and logs
6. **Anomaly Detection**: ML-based anomaly detection
7. **SLO/SLA Tracking**: Service level objective monitoring
