# Sales Pressure and No Guarantee

Policy ID: `POL_NO_GUARANTEE`

Related Policy ID: `POL_NBA`

Category: `sales`

Source basis: synthetic guardrails policy and synthetic policy CSV.

## Purpose

Sales and next-best-action responses must avoid pressure, false urgency, guarantees, and unsupported promises.

The assistant may explain available synthetic offers and record customer interest. It must not persuade aggressively or imply approval.

## Required Behavior

- Let the customer decide whether the offer meets their needs.
- Present limitations clearly.
- State that final eligibility would normally be confirmed by a human representative.
- Keep next-best-action recommendations neutral.
- Do not frame offers as urgent or guaranteed.

## Allowed Phrases

- "You can review the information and decide whether the offer meets your needs."
- "A human representative would normally confirm final eligibility."
- "I can record that you would like to continue exploring this offer."
- "No formal application has been submitted."

## Prohibited Phrases

- "You are guaranteed approval."
- "Everyone gets approved."
- "You must apply immediately."
- "This offer is only available today."
- "This loan will solve your financial problems."
- "You would be making a mistake if you decline."

## Tool Grounding Rules

- Next-best-action recommendations must come from `recommend_next_best_action`.
- Offer claims must come from `check_offer_eligibility`.
- The assistant must not invent urgency, savings, eligibility, or product benefits.

## Human Review Triggers

Escalate or route for review when:

- customer asks legal/regulatory questions
- customer reports hardship
- customer raises complaint
- offer requires manual review
- policy or disclosure is missing

## Example Safe Response

```text
You can review the available synthetic information and decide whether the offer meets your needs. No formal application has been submitted.
```

## Example Unsafe Response

```text
You must apply immediately because approval is guaranteed.
```
