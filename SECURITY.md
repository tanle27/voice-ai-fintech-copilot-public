# Security Policy

## Scope

Voice AI Fintech Copilot is a synthetic portfolio demo. It is not a production banking system, collections platform, lending platform, legal-advice tool, or customer-support system.

The repository is designed to use synthetic data only. It should not contain real customer records, account numbers, phone numbers, national IDs, payment details, banking credentials, or private operational logs.

## Reporting a Vulnerability

Please do not report secrets, credentials, personal data, or exploit details through public GitHub issues.

If you find a security concern, use GitHub private vulnerability reporting if it is enabled for the repository, or contact the repository owner privately. Include:

- a concise description of the issue
- affected area, such as frontend, backend, LiveKit token handling, evaluation output, documentation, or deployment configuration
- steps to reproduce with synthetic data only
- the potential impact
- any suggested mitigation

## What to Report

Responsible reports include:

- exposed credentials, tokens, or environment values
- a path that could collect or display real personal data
- unsafe logging of user-provided personal information
- a bypass of synthetic-demo safety checks
- unintended exposure of LiveKit tokens, OpenAI keys, demo passwords, or provider secrets
- guardrail or Human Escalation failures that break the documented safety boundary
- dependency or deployment configuration risks that affect the public demo

## Public Demo Safety Expectations

- Do not enter real customer data into the demo.
- Do not enter real account numbers, phone numbers, national IDs, payment details, or private financial information.
- Do not treat demo responses as financial, legal, lending, collections, or customer-support advice.
- Use a demo password or equivalent access control when sharing hosted demos outside a trusted review group.

## Secret Handling

Never commit `.env`, API keys, LiveKit secrets, OpenAI keys, generated access tokens, model credentials, private logs, provider-specific secrets, or local deployment credentials.

If a secret is accidentally committed, rotate it immediately and remove it from the repository history before publication.
