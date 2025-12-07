# Read API Deployment Checklist

## Pre-Deployment

- [ ] Review `.env.example` and create `.env` file
- [ ] Set production `JWT_SECRET` (use `openssl rand -base64 64`)
- [ ] Configure `CORS_ORIGINS` for production domains
- [ ] Review connection pool settings (`MATERIALIZE_POOL_MIN/MAX`)
- [ ] Verify Materialize is running and healthy

## Infrastructure Setup

- [ ] Run `./scripts/init.sh` to initialize environment
  - [ ] Services started (Redpanda, Materialize, Qdrant, etc.)
  - [ ] Kafka topics created
  - [ ] Materialize sources created
  - [ ] Materialize views created
  - [ ] Database migrations applied

## Service Deployment

- [ ] Build Read API image: `docker compose build api-read`
- [ ] Start Read API: `docker compose up -d api-read`
- [ ] Check service logs: `docker compose logs -f api-read`
- [ ] Verify health check: `curl http://localhost:8001/health`

## Functional Verification

### Endpoints Testing

- [ ] Pipeline endpoints
  - [ ] `GET /pipeline` returns 200 with valid JWT
  - [ ] `GET /pipeline/stages` returns aggregated data
  - [ ] Pagination works (`?page=1&page_size=10`)
  - [ ] Filtering works (`?account_id=...`, `?stage=proposal`)

- [ ] Project endpoints
  - [ ] `GET /projects` returns project list
  - [ ] `GET /projects/{id}/health` returns project details
  - [ ] Health scores calculated correctly

- [ ] Finance endpoints
  - [ ] `GET /finance/ar-aging` returns AR aging report
  - [ ] Aging buckets populated (0-30, 31-60, 61-90, 90+)

- [ ] Client portal endpoints
  - [ ] `GET /clients/{id}/portal` returns portal data
  - [ ] `GET /clients/{id}/projects` returns client projects
  - [ ] Client users restricted to own data

### Authorization Testing

- [ ] Endpoints reject requests without `Authorization` header (401)
- [ ] Endpoints reject invalid JWT tokens (401)
- [ ] Endpoints reject expired tokens (401)
- [ ] Endpoints enforce role-based access
  - [ ] Admin can access all resources
  - [ ] Client can only access own account data
  - [ ] PM can access project data
  - [ ] Finance can access AR aging

### Performance Testing

- [ ] Response times acceptable (<200ms for cached, <500ms for uncached)
- [ ] Caching working (verify cache hit logs)
- [ ] Connection pool not exhausted under load
- [ ] No memory leaks over 1 hour runtime

## Integration Testing

- [ ] Frontend portals can connect to Read API
  - [ ] Client portal (`http://localhost:3000`)
  - [ ] Admin portal (`http://localhost:3002`)
- [ ] JWT tokens from auth service accepted
- [ ] CORS configured correctly (no CORS errors in browser)

## Monitoring & Observability

- [ ] Prometheus scraping metrics (if instrumented)
- [ ] Grafana dashboards showing data
- [ ] Loki collecting logs
- [ ] Structured logs include correlation IDs
- [ ] Log level appropriate for environment

## Data Verification

- [ ] Materialize views populated
  ```bash
  docker exec stream-lakehouse-materialize \
    psql -U materialize -c "SELECT COUNT(*) FROM mv_pipeline;"
  ```
- [ ] View data matches source events
- [ ] Materialization lag acceptable (<5 seconds)

## Security Checklist

- [ ] `JWT_SECRET` is strong random value (not default)
- [ ] `JWT_SECRET` stored securely (environment variable, not in code)
- [ ] CORS origins restricted to known domains
- [ ] No sensitive data in logs
- [ ] TLS/HTTPS enabled (production only)
- [ ] Rate limiting configured (production only)

## Rollback Plan

In case of issues:

1. **Stop Read API**:
   ```bash
   docker compose stop api-read
   ```

2. **Revert docker-compose.yml** (if needed):
   ```bash
   git checkout docker-compose.yml
   ```

3. **Restore old service** (if applicable):
   ```bash
   docker compose up -d api-query  # Old service
   ```

4. **Check logs for errors**:
   ```bash
   docker compose logs api-read > rollback-logs.txt
   ```

## Post-Deployment Validation

- [ ] All 4 endpoint groups responding correctly
- [ ] Authorization working as expected
- [ ] Caching reducing database load
- [ ] No errors in logs after 30 minutes
- [ ] Frontend portals fully functional
- [ ] Performance metrics within SLA

## Production-Only Steps

- [ ] TLS certificates configured
- [ ] Load balancer health checks configured
- [ ] Auto-scaling rules defined (if using)
- [ ] Backup strategy for Materialize data
- [ ] Disaster recovery plan documented
- [ ] On-call rotation notified of deployment

## Documentation

- [ ] Deployment guide reviewed: `services/api_read/DEPLOYMENT.md`
- [ ] Environment variables documented in `.env.example`
- [ ] API documentation accessible: `http://localhost:8001/docs`
- [ ] Architecture decisions documented: `docs/adrs/ADR-002-materialize-for-cqrs.md`

## Sign-off

- [ ] Development team approved
- [ ] QA testing passed
- [ ] Security review completed (production only)
- [ ] Product owner notified

---

## Quick Reference Commands

```bash
# Start services
docker compose up -d

# Check service status
docker compose ps

# View logs
docker compose logs -f api-read

# Health check
curl http://localhost:8001/health

# API documentation
open http://localhost:8001/docs

# Stop services
docker compose down

# Restart Read API
docker compose restart api-read

# View Materialize views
docker exec stream-lakehouse-materialize \
  psql -U materialize -c "\dv"
```

## Troubleshooting Quick Links

- **Connection errors**: See DEPLOYMENT.md → Troubleshooting → Connection Issues
- **JWT errors**: See DEPLOYMENT.md → Troubleshooting → JWT Token Issues
- **Missing data**: See DEPLOYMENT.md → Troubleshooting → Missing Materialized Views
- **Performance**: See DEPLOYMENT.md → Troubleshooting → Performance Issues

---

**Deployment Date**: ___________
**Deployed By**: ___________
**Environment**: ☐ Development ☐ Staging ☐ Production
**Version/Commit**: ___________
