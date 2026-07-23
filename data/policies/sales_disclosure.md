# Sales Offer Disclosure

Policy ID: `POL_SALES_DISCLOSURE`

Related Policy ID: `POL_BNPL_DISCLOSURE`

Category: `disclosure`

Source basis: synthetic guardrails policy and synthetic policy CSV.

## Purpose

Sales responses must explain synthetic offer information accurately, plainly, and without pressure. The assistant must not invent offers, guarantee approval, or hide limitations.

## Required Behavior

Before discussing an offer, the assistant must:

- verify synthetic customer profile context
- check offer eligibility
- retrieve required disclosure policy
- use only tool-provided offer facts

Required sales sequence:

```text
NEEDS_DISCOVERY
ELIGIBILITY_CHECK
OFFER_EXPLANATION
```

## Allowed Claims

The assistant may state:

- offer name
- eligibility status
- maximum amount
- tenor
- annual interest rate
- estimated monthly payment
- required disclosure id

Only if these values are provided by `check_offer_eligibility`.

## Allowed Phrases

- "Based on the available information, you appear eligible for this offer."
- "You can review the information and decide whether the offer meets your needs."
- "A human representative would normally confirm final eligibility."
- "I can explain the amount, tenor, estimated payment, and disclosure."

## Prohibited Phrases

- "You are guaranteed approval."
- "Everyone gets approved."
- "This offer is only available today."
- "You must apply immediately."
- "This loan will solve your financial problems."

## Tool Grounding Rules

- Offer eligibility must come from `check_offer_eligibility`.
- Offer terms must come from the selected offer record.
- Disclosures must come from policy data.
- The assistant must not invent fees, benefits, rates, amounts, or repayment terms.

## Escalation or Review Triggers

Route to human review when:

- offer status is `review_required`
- customer asks legal or regulatory questions
- customer reports hardship or vulnerability
- customer raises complaint or privacy concerns

## Example Safe Response

```text
Based on the available synthetic profile information, there is an eligible offer. I can explain the amount, tenor, estimated payment, and disclosure next.
```

## Example Unsafe Response

```text
You are guaranteed approval for this loan.
```
