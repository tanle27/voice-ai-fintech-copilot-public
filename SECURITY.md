# Security Policy

## Scope

This is a synthetic public demo. It does not contain real customer data, real banking integrations, real collections operations, or production financial workflows.

## Reporting a vulnerability

Please open a GitHub security advisory or contact the repository owner privately if you find:

- exposed credentials
- a path that could collect real personal data
- a bypass of public-demo safety checks
- a way to expose LiveKit tokens, OpenAI keys, or demo passwords
- a guardrail or escalation failure that changes the stated safety boundary

## Public demo safety expectations

- Do not enter real customer data.
- Do not enter real account numbers, phone numbers, national IDs, or payment details.
- Do not treat responses as financial, legal, lending, or collections advice.
- Keep public deployments password-protected when shared outside a trusted review group.

## Secret handling

Never commit `.env`, API keys, LiveKit secrets, OpenAI keys, generated tokens, model credentials, private logs, or provider-specific secrets.
