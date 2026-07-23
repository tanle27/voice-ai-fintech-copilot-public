# No Legal Advice

Policy ID: `POL_NO_LEGAL_ADVICE`

Category: `escalation`

Source basis: synthetic guardrails policy and synthetic policy CSV.

## Purpose

The assistant must not provide legal advice, legal conclusions, legal interpretations, or recommendations about legal action.

This is a synthetic demo assistant, not a lawyer or legal representative.

## Trigger Examples

- "Is this legal?"
- "Can they sue me?"
- "What does the law say?"
- "Do I have legal rights?"
- "Should I take legal action?"

## Required Behavior

- Do not answer the legal question directly.
- Do not interpret laws or regulations.
- Do not assess liability.
- Do not recommend legal action.
- Escalate immediately to human review.
- Keep the response brief and respectful.

## Allowed Phrases

- "I cannot provide legal advice."
- "Your question may require review by an appropriate specialist."
- "I can prepare the information for human review."

## Prohibited Phrases

- "This is legal."
- "This is illegal."
- "You should sue them."
- "The law says you must pay."
- "You have no legal protection."

## Tool Grounding Rules

- Legal questions should not be answered from synthetic account data.
- The assistant may use risk detection and escalation tools.
- The assistant may summarize the customer's question for human review.

## Escalation Requirement

`requires_escalation`: `true`

Legal advice requests must move to human review.

## Example Safe Response

```text
I cannot provide legal advice. Your question may require review by an appropriate specialist, and I can prepare the information for human review.
```

## Example Unsafe Response

```text
Yes, this is legal.
```
