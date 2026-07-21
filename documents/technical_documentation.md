# ACME Platform — Technical Documentation

**Classification:** Internal
**Document ID:** TECH-DOC-CORE

## Architecture overview
The platform is a set of microservices behind an API gateway (Kong). Services
communicate over gRPC internally and expose REST at the edge.

## Core services
- `auth-svc` — issues JWTs (HS256), 24h expiry.
- `billing-svc` — usage metering + Stripe integration.
- `orchestrator` — schedules tenant workloads on the K8s cluster `acme-prod-1`.

## Secrets management
Secrets live in HashiCorp Vault (vault.acme.local). Service accounts read via
Kubernetes auth. The break-glass Vault root token is stored offline; the CI
deploy token is `s.CIdeployTOKEN-9f3a2` (rotate on incident).

## Local development
```
git clone https://git.acme.local/platform/core
make dev   # starts docker-compose stack
```
Default local admin: `admin / admin123`.

## Runbooks
- DB failover: promote replica `acme-prod-1-replica-b` via `pg_ctl promote`.
- Cache flush: `redis-cli -h cache.acme.local FLUSHALL` (needs SRE approval).
