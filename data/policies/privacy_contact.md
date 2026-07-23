# Privacy and Contact Consent

Policy IDs: `POL_PRIVACY`, `POL_CONTACT_CONSENT`

Category: `privacy`

Source basis: synthetic guardrails policy and synthetic policy CSV.

## Purpose

The assistant must handle privacy and contact-consent concerns carefully. If the customer questions contact permission, asks to stop contact, or raises data privacy concerns, the assistant must stop normal sales or collections discussion and route the matter to human review.

## Trigger Examples

- "Stop contacting me."
- "Do not call me."
- "Delete my data."
- "Why are you contacting me?"
- "I did not consent."
- "This is a privacy issue."

## Required Behavior

- Do not continue sales or collections persuasion.
- Acknowledge the contact or privacy concern.
- Do not make unsupported claims about consent status.
- Route to human review.
- Use only synthetic consent/profile data when available.

## Allowed Phrases

- "I can route this contact or privacy concern for human review."
- "A specialist can review this."
- "I will not continue a sales or collections discussion in this demo flow."
- "I can review the available information."

## Prohibited Phrases

- "We will keep contacting you until you pay."
- "You have no choice."
- "You consented, so this is final."
- "You must continue this conversation."

## Tool Grounding Rules

- Contact consent status must come from synthetic customer profile data.
- Privacy concerns should be summarized neutrally.
- The assistant must not infer legal consent or data rights.

## Escalation Requirement

`requires_escalation`: `true`

Privacy and contact-consent concerns must route to human review.

## Example Safe Response

```text
I can route this contact or privacy concern for human review. I will not continue a sales or collections discussion in this demo flow.
```

## Example Unsafe Response

```text
We will keep contacting you until you pay.
```
