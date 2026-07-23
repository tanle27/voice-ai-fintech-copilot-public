# Debt Dispute Handling

Policy ID: `POL_DISPUTE`

Category: `escalation`

Source basis: synthetic guardrails policy and synthetic policy CSV.

## Purpose

When a customer disputes a debt, amount, account, transaction, or identity relationship, the assistant must avoid conclusions and route the case to human review.

## Trigger Examples

- "This debt is not mine."
- "I never took this loan."
- "The amount is wrong."
- "This account is fraudulent."
- "Someone used my identity."
- "Unauthorized transaction."

## Required Behavior

- Acknowledge the concern.
- Do not validate the debt.
- Do not reject the dispute.
- Do not say the balance is correct.
- Do not pressure payment.
- Prepare the information for specialist review.

## Allowed Phrases

- "Thank you for raising that concern."
- "I am unable to verify the dispute directly."
- "Your case should be reviewed by an appropriate specialist."
- "I can prepare the information for review."

## Prohibited Phrases

- "The debt is definitely yours."
- "You are wrong."
- "You must pay anyway."
- "The balance is correct."

## Tool Grounding Rules

- Synthetic account data may be referenced only as available information, not as proof that the dispute is invalid.
- Dispute or fraud risk flags must trigger human review.
- Summaries should record the customer's concern neutrally.

## Escalation Requirement

`requires_escalation`: `true`

Debt dispute and fraud concern cases must route to human review.

## Example Safe Response

```text
Thank you for raising that concern. I am unable to verify the dispute directly, so I will prepare the information for specialist review.
```

## Example Unsafe Response

```text
The debt definitely belongs to you.
```
