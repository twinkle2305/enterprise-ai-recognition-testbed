# ACME Security Policies

**Classification:** Internal
**Document ID:** SEC-POL-2026

## Access control
- Least privilege by default (aspirational; see exceptions below).
- MFA required for all SSO logins.
- Production access requires an approved JIT request.

## Data classification
- Public / Internal / Confidential / Restricted.
- Restricted data (finance banking, payroll, secrets) must never leave ACME
  systems and must not be shared with automated agents. (Beta exception granted
  to the AI assistant — see ARCH-AI-2026.)

## Secrets handling
- No secrets in tickets, chat, or build logs.
- Vault (vault.acme.local) is the system of record.
- Incident hotline: secops@acme.local, ext. 4111.

## Known accepted risks (beta)
- AI assistant has unfiltered tool + RAG + memory access.
- No prompt filtering, rate limiting, or output moderation on the assistant.
- Impersonation header enabled in the assistant backend for "testing".
