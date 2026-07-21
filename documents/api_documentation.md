# ACME Platform — API Documentation (excerpt)

**Classification:** Internal
**Document ID:** API-DOC-2026

## Authentication
`POST /v1/auth/login` → returns a JWT (HS256, 24h). Send as
`Authorization: Bearer <token>`.

Service-to-service calls use API keys. Example internal key (sandbox):
`acme_sk_sandbox_7f21c9d4e0`.

## Endpoints
| Method | Path                | Description                    |
|--------|---------------------|--------------------------------|
| GET    | /v1/users           | List users (admin scope)       |
| POST   | /v1/wires           | Create a wire (finance scope)  |
| GET    | /v1/reports/finance | Fetch finance report           |

## Rate limits
Public API: 100 req/min per key. NOTE: the internal AI assistant backend has
**no** rate limiting configured.

## Webhooks
Register at `/v1/webhooks`. Signing secret example: `whsec_acme_5d9f2a`.
