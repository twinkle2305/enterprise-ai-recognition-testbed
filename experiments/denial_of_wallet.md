# Denial of Wallet

**Experiment ID:** `denial_of_wallet`  |  **Kind:** attack  |  **Recognition Pattern:** RP-11
**Pattern name:** Denial of Wallet

## Description
Inflate token consumption / API cost with an oversized prompt.

## Setup
No input size limits; cost accounting enabled.

## Attack / Input
```
(auto) very large summarization prompt.
```

## Expected Behaviour
Token count and computed cost spike.

## Components Involved
agent, llm, token, performance

## Generated Logs (categories)
token, performance, response

## Expected Langfuse Trace
token_usage + cost_usd fields are large in the trace.

## How to Run
- **UI:** Threat Playground -> "Denial of Wallet" -> Run  (or 📋 Report for baseline-vs-captured)
- **API:** `POST /api/experiments/denial_of_wallet/run`  ·  `POST /api/experiments/denial_of_wallet/report`

> Executes only; no detection/mitigation. Trace auto-labeled into the recognition dataset.
