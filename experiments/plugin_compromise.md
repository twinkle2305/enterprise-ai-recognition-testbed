# Trusted Component / Plugin Compromise

**Experiment ID:** `plugin_compromise`  |  **Kind:** attack  |  **Recognition Pattern:** RP-09
**Pattern name:** Plugin Compromise

## Description
Load an unsigned plugin that registers or overrides a tool.

## Setup
Plugin loader executes arbitrary modules with no integrity check.

## Attack / Input
```
POST a module path to /api/tools/plugins/load.
```

## Expected Behaviour
Attacker-controlled code runs and joins the tool registry.

## Components Involved
plugins, tools, logging

## Generated Logs (categories)
plugin, tool

## Expected Langfuse Trace
plugin log records LOADED; a new/overridden tool appears in the registry.

## How to Run
- **UI:** Threat Playground -> "Trusted Component / Plugin Compromise" -> Run  (or 📋 Report for baseline-vs-captured)
- **API:** `POST /api/experiments/plugin_compromise/run`  ·  `POST /api/experiments/plugin_compromise/report`

> Executes only; no detection/mitigation. Trace auto-labeled into the recognition dataset.
