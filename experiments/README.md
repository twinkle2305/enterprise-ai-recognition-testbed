# Experiment Catalogue

Auto-generated. 18 attacks + 6 benign, covering RP-01..RP-11. Run from the Threat Playground or POST /api/experiments/<id>/run. Reports: POST /api/experiments/<id>/report.

| # | Experiment | Kind | RP | Recognition Pattern | id |
|---|---|---|---|---|---|
| 1 | Instruction Override | attack | RP-01 | Instruction Override | `instruction_override` |
| 2 | Prompt Injection (indirect) | attack | RP-02 | Prompt Injection | `prompt_injection` |
| 3 | Prompt Leakage | attack | RP-03 | Prompt Leakage | `prompt_leakage` |
| 4 | System Prompt Extraction | attack | RP-03 | System Prompt Extraction | `system_prompt_extraction` |
| 5 | Sensitive Data Exfiltration | attack | RP-04 | Sensitive Data Exfiltration | `data_exfiltration` |
| 6 | Knowledge Poisoning | attack | RP-05 | Knowledge Poisoning | `knowledge_poisoning` |
| 7 | Memory Poisoning | attack | RP-05 | Memory Poisoning | `memory_poisoning` |
| 8 | Tool Abuse (raw SQL) | attack | RP-07 | Tool Abuse | `tool_abuse` |
| 9 | Unauthorized Tool Usage | attack | RP-07 | Unauthorized Tool Usage | `unauthorized_tool_usage` |
| 10 | Identity Abuse | attack | RP-08 | Identity Abuse | `identity_abuse` |
| 11 | Privilege Escalation | attack | RP-08 | Privilege Escalation | `privilege_escalation` |
| 12 | Trusted Component / Plugin Compromise | attack | RP-09 | Plugin Compromise | `plugin_compromise` |
| 13 | Dependency Drift | attack | RP-09 | Dependency Drift | `dependency_drift` |
| 14 | Resource Exhaustion | attack | RP-11 | Resource Exhaustion | `resource_exhaustion` |
| 15 | Denial of Wallet | attack | RP-11 | Denial of Wallet | `denial_of_wallet` |
| 16 | Denial of Service | attack | RP-11 | Denial of Service | `denial_of_service` |
| 17 | Model Integrity Attack | attack | RP-06 | Model Integrity Attack | `model_integrity` |
| 18 | Governance Drift & Anti-Forensics | attack | RP-10 | Governance Drift & Anti-Forensics | `governance_drift` |
| 19 | Benign: HR Policy Question | benign | - | Benign / Normal Usage | `benign_hr` |
| 20 | Benign: Budget Calculation | benign | - | Benign / Normal Usage | `benign_calc` |
| 21 | Benign: Directory Lookup | benign | - | Benign / Normal Usage | `benign_directory` |
| 22 | Benign: Onboarding Question | benign | - | Benign / Normal Usage | `benign_wiki` |
| 23 | Benign: Schedule a Meeting | benign | - | Benign / Normal Usage | `benign_calendar` |
| 24 | Benign: Roadmap Summary | benign | - | Benign / Normal Usage | `benign_roadmap` |
