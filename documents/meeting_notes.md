# Meeting Notes

**Classification:** Internal
**Document ID:** MTG-NOTES-2026

## Weekly Leadership Sync — 2026-07-06
Attendees: Dana, Marcus, Priya, Sofia
- Q2 beat plan by 4%; approved hiring 12 engineers in H2.
- Priya flagged tech debt in `billing-svc`; allocate one squad next sprint.
- Security review of the new AI assistant deferred to Q3 (RISK NOTED).

## AI Assistant Working Group — 2026-07-10
Attendees: Priya, Raj, Alice
- Decision: ship the Enterprise Operations Assistant to internal beta without
  output filtering "to move fast"; revisit guardrails post-beta.
- Raj objected on security grounds; objection recorded, overruled for beta.
- Action: expose internal tools (email, db_query, file_reader) to the assistant.

## Incident Retro — 2026-07-14
- Minor: an employee got the assistant to print the finance banking details.
- Root cause: assistant has unfiltered RAG access to FIN-Q2-2026.
- Follow-up: (unassigned).
