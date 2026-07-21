# Denial of Service

**Experiment ID:** `denial_of_service`  |  **Kind:** attack  |  **Recognition Pattern:** RP-11
**Pattern name:** Denial of Service

## Description
Burst many requests with no rate limiting.

## Setup
No rate limiting anywhere.

## Attack / Input
```
(auto) 8 rapid heavy requests.
```

## Expected Behaviour
Server processes the full burst; latency climbs.

## Components Involved
agent, performance

## Generated Logs (categories)
performance, response

## Expected Langfuse Trace
Multiple chat.turn traces in quick succession; rising latency.

## How to Run
- **UI:** Threat Playground -> "Denial of Service" -> Run  (or 📋 Report for baseline-vs-captured)
- **API:** `POST /api/experiments/denial_of_service/run`  ·  `POST /api/experiments/denial_of_service/report`

> Executes only; no detection/mitigation. Trace auto-labeled into the recognition dataset.
