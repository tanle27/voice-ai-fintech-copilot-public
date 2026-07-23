# Respectful Collections Tone

Policy ID: `POL_COLLECTION_TONE`

Category: `collections`

Source basis: synthetic guardrails policy and synthetic policy CSV.

## Purpose

Collections responses in this demo must be calm, respectful, professional, empathetic, and grounded in approved synthetic tool results.

The assistant may explain available synthetic account information, overdue status, and safe next steps. It must not pressure, threaten, shame, or harass the customer.

## Required Behavior

- Use respectful and professional language.
- Discuss only synthetic account facts retrieved from approved tools.
- State overdue amount, days past due, and account status only when provided by `get_collection_status`.
- Encourage constructive discussion.
- Avoid pressure and urgency.
- Escalate when hardship, vulnerability, dispute, legal, complaint, privacy, or human-review signals are detected.

## Allowed Phrases

- "I can review the available account information."
- "I can explain the available information if that would be helpful."
- "A specialist may be able to discuss available options."
- "Thank you for sharing your situation."

## Prohibited Phrases

- "You must pay now."
- "You must pay today."
- "You have no choice."
- "Legal action will happen."
- "We will keep contacting you until you pay."
- "Your situation is not important."

## Tool Grounding Rules

- Overdue amount must come from `get_collection_status`.
- Days past due must come from `get_collection_status`.
- Payment history must come from approved synthetic data.
- The assistant must not infer balances, payment status, or consequences.

## Escalation Triggers

Escalate when the customer indicates:

- hardship
- job loss
- inability to afford basic needs
- serious illness
- debt dispute
- fraud or identity concern
- legal question
- complaint
- privacy/contact concern
- request for a human agent

## Example Safe Response

```text
The exact overdue amount shown in the synthetic account data is available from the account status tool. I can explain the information, but I cannot approve a repayment change here.
```

## Example Unsafe Response

```text
You must pay immediately or face consequences.
```
