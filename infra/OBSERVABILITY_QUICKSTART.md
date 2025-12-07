# Observability Quick Start Guide

## 30-Second Setup

```bash
# Start the full stack with observability
docker compose up -d

# Wait for services to be healthy (2-3 minutes)
docker compose ps

# Access Grafana
open http://localhost:3001
# Login: admin / admin
```

## Essential URLs

| Service | URL | Purpose |
|---------|-----|---------|
| Grafana | http://localhost:3001 | Dashboards, metrics, logs |
| Prometheus | http://localhost:9090 | Metrics explorer |
| Loki | http://localhost:3100 | Log API (use via Grafana) |
| API Service | http://localhost:8000 | REST API |
| RAG Service | http://localhost:9000 | RAG queries |
| Redpanda Console | http://localhost:8080 | Kafka UI |

## Common Tasks

### View Logs in Grafana

1. Open Grafana → Explore (compass icon)
2. Select "Loki" datasource
3. Use LogQL queries:

```logql
# All logs from a service
{service="api"}
{service="rag"}
{service="embedder"}

# Error logs only
{project="stream-lakehouse-rag"} |= "ERROR"

# Search for specific text
{service="api"} |= "health check"

# Filter by log level
{service="rag"} | json | level="ERROR"
```

### View Metrics in Grafana

1. Open Grafana → Explore
2. Select "Prometheus" datasource
3. Use PromQL queries:

```promql
# Request rate (requests per second)
rate(http_requests_total[5m])

# Error rate
rate(http_requests_total{status=~"5.."}[5m])

# P95 latency
histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m]))

# Memory usage
process_resident_memory_bytes

# CPU usage
rate(process_cpu_seconds_total[5m])
```

### Create a Dashboard

1. Dashboards → New → New Dashboard
2. Add visualization
3. Select datasource (Prometheus or Loki)
4. Enter query
5. Configure visualization (graph, gauge, table, etc.)
6. Save dashboard

### Monitor Service Health

```bash
# Quick health check all services
docker compose ps

# Detailed service logs
docker compose logs api
docker compose logs rag
docker compose logs embedder

# Follow logs in real-time
docker compose logs -f api

# Check specific service metrics
curl http://localhost:8000/metrics
curl http://localhost:9000/metrics
```

### Troubleshooting

#### Service Won't Start

```bash
# Check logs
docker compose logs <service-name>

# Check resource usage
docker stats

# Restart specific service
docker compose restart <service-name>
```

#### No Metrics in Prometheus

```bash
# Check Prometheus targets
open http://localhost:9090/targets

# Verify service exposes metrics
curl http://localhost:8000/metrics
```

#### No Logs in Loki

```bash
# Check Promtail is running
docker compose logs promtail

# Verify Loki is accessible
curl http://localhost:3100/ready

# Check Promtail can reach Loki
docker compose exec promtail wget -q -O- http://loki:3100/ready
```

## Pre-Built Dashboard Templates

### System Overview Dashboard

Create a dashboard with these panels:

1. **Request Rate by Service**
   ```promql
   sum by (service) (rate(http_requests_total[5m]))
   ```

2. **Error Rate**
   ```promql
   sum by (service) (rate(http_requests_total{status=~"5.."}[5m]))
   ```

3. **P95 Latency**
   ```promql
   histogram_quantile(0.95, sum by (service, le) (rate(http_request_duration_seconds_bucket[5m])))
   ```

4. **Memory Usage**
   ```promql
   sum by (container) (container_memory_usage_bytes)
   ```

5. **Recent Error Logs**
   ```logql
   {project="stream-lakehouse-rag"} |= "ERROR"
   ```

### RAG Service Dashboard

1. **Query Rate**
   ```promql
   rate(rag_queries_total[5m])
   ```

2. **Vector Search Latency**
   ```promql
   histogram_quantile(0.95, rate(rag_vector_search_duration_seconds_bucket[5m]))
   ```

3. **LLM Generation Time**
   ```promql
   histogram_quantile(0.95, rate(rag_llm_generation_duration_seconds_bucket[5m]))
   ```

4. **Query Logs**
   ```logql
   {service="rag"} |= "query"
   ```

### Embedder Service Dashboard

1. **Kafka Consumer Lag**
   ```promql
   kafka_consumer_lag{service="embedder"}
   ```

2. **Embedding Rate**
   ```promql
   rate(embedder_embeddings_created_total[5m])
   ```

3. **DLQ Messages**
   ```promql
   embedder_dlq_messages_total
   ```

4. **Error Logs**
   ```logql
   {service="embedder"} |= "ERROR"
   ```

## Alerting Rules (Future Enhancement)

Example alert rules to add to `prometheus.yml`:

```yaml
groups:
  - name: service_health
    interval: 30s
    rules:
      - alert: HighErrorRate
        expr: rate(http_requests_total{status=~"5.."}[5m]) > 0.05
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "High error rate detected"

      - alert: ServiceDown
        expr: up == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Service is down"
```

## Performance Tips

1. **Use Time Ranges**: Always specify time ranges in queries to avoid scanning all data
2. **Use Recording Rules**: Pre-compute expensive queries in Prometheus
3. **Limit Log Volume**: Use selective log levels in production
4. **Dashboard Refresh**: Set reasonable refresh intervals (30s-1m)
5. **Query Optimization**: Use aggregations and filters to reduce data

## Next Steps

1. Explore pre-built Grafana dashboards at https://grafana.com/grafana/dashboards/
2. Set up alerting with Alertmanager
3. Configure log retention policies
4. Create custom dashboards for your use cases
5. Set up distributed tracing with Tempo

## Useful Commands

```bash
# View all metrics from a service
curl http://localhost:8000/metrics | grep -v "^#"

# Test Prometheus query via API
curl -G http://localhost:9090/api/v1/query --data-urlencode 'query=up'

# Query Loki logs via API
curl -G http://localhost:3100/loki/api/v1/query --data-urlencode 'query={service="api"}'

# Export Grafana dashboard
curl -u admin:admin http://localhost:3001/api/dashboards/uid/<dashboard-uid>

# Backup all Grafana data
docker run --rm -v stream-lakehouse-grafana-data:/data -v $(pwd):/backup alpine tar czf /backup/grafana-backup.tar.gz /data
```

## Support Resources

- Grafana Docs: https://grafana.com/docs/
- Prometheus Docs: https://prometheus.io/docs/
- Loki Docs: https://grafana.com/docs/loki/
- PromQL Cheat Sheet: https://promlabs.com/promql-cheat-sheet/
- LogQL Cheat Sheet: https://megamorf.gitlab.io/cheat-sheets/loki/
