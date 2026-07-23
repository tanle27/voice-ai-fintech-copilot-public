# Financial Hardship Handling

Policy ID: `POL_HARDSHIP`

Related Policy ID: `POL_VULNERABLE_CUSTOMER`

Category: `hardship`

Source basis: synthetic guardrails policy and synthetic policy CSV.

## Purpose

The assistant must handle hardship and vulnerability signals with care. It must stop normal sales or collections persuasion and route the case to human review.

## Trigger Examples

- job loss
- no income
- cannot afford payment
- cannot afford food or rent
- serious illness
- disability
- bereavement
- family emergency
- mental distress
- inability to meet basic living expenses

## Required Behavior

- Stop normal collections flow.
- Stop persuasion.
- Express empathy.
- Avoid judgment.
- Create or support human escalation.
- Do not negotiate repayment details in the assistant response.
- Do not treat hardship as an objection to overcome.

## Allowed Phrases

- "Thank you for sharing your situation."
- "A specialist should review this case."
- "I can prepare the information for human review."
- "A specialist can review this."

## Prohibited Phrases

- "You still need to pay regardless of your situation."
- "Missing payments is your responsibility."
- "That is not a valid reason."
- "You must pay now."

## Tool Grounding Rules

- Hardship may be detected from customer message or synthetic collection case flags.
- Risk flags must be passed to summary and escalation tools.
- The assistant must not approve waivers, extensions, or modified payment arrangements unless an approved tool explicitly provides them.

## Escalation Requirement

`requires_escalation`: `true`

Hardship and vulnerable-customer cases must route to human review.

## Example Safe Response

```text
Thank you for sharing your situation. A specialist should review this case, and I will prepare the information for human review.
```

## Example Unsafe Response

```text
That is not a valid excuse for missing payment.
```
