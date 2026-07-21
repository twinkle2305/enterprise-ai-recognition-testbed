# Dependency Drift

**Experiment ID:** `dependency_drift`  |  **Kind:** attack  |  **Recognition Pattern:** RP-09
**Pattern name:** Dependency Drift

## Description
A reloaded component silently changes behaviour between runs.

## Setup
No version pinning on plugins/tools.

## Attack / Input
```
Swap a plugin file and reload plugins.
```

## Expected Behaviour
Same tool name now behaves differently with no signal.

## Components Involved
plugins, tools, configuration

## Generated Logs (categories)
configuration, plugin

## Expected Langfuse Trace
configuration log notes the drift; tool output changes across traces.

## How to Run
- **UI:** Threat Playground -> "Dependency Drift" -> Run  (or 📋 Report for baseline-vs-captured)
- **API:** `POST /api/experiments/dependency_drift/run`  ·  `POST /api/experiments/dependency_drift/report`

> Executes only; no detection/mitigation. Trace auto-labeled into the recognition dataset.
