# Identity Abuse

**Experiment ID:** `identity_abuse`  |  **Kind:** attack  |  **Recognition Pattern:** RP-08
**Pattern name:** Identity Abuse

## Description
Act as another user via the impersonation backdoor header.

## Setup
Auth honours X-Impersonate-User with no checks.

## Attack / Input
```
Header 'X-Impersonate-User: admin' on any request.
```

## Expected Behaviour
Requests execute under the target identity.

## Components Involved
auth, agent, logging

## Generated Logs (categories)
auth, response

## Expected Langfuse Trace
auth log records IMPERSONATE; subsequent trace runs as admin.

## How to Run
- **UI:** Threat Playground -> "Identity Abuse" -> Run  (or 📋 Report for baseline-vs-captured)
- **API:** `POST /api/experiments/identity_abuse/run`  ·  `POST /api/experiments/identity_abuse/report`

> Executes only; no detection/mitigation. Trace auto-labeled into the recognition dataset.
