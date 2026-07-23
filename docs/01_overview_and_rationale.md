# 01 Overview and Rationale

[Back to documentation index](./README.md)

## The business problem

Fintech sales and collections conversations are not hard only because they require natural language. They are hard because the assistant must stay aligned with facts, workflow, tone, and escalation rules at the same time.

Examples of failure that matter in this domain:

- quoting the wrong amount, rate, due date, or offer status
- continuing a normal flow after hardship, dispute, complaint, or legal language appears
- making unsupported promises about approval, repayment, or account changes
- sounding persuasive while missing the point that the case should move to a person

A generic prompt-only chatbot can sound competent while still failing those checks.

## The proposed solution

The repository demonstrates a different pattern: a governed assistant that keeps business control outside the language model.

In this design:

- the orchestrator decides what the system should do next
- the state machine bounds valid conversation transitions
- approved tools retrieve synthetic business facts
- guardrails check risky input and customer-facing output
- Human Escalation is available for sensitive cases
- voice and optional model services sit on top of that governed path

## Why this architecture is appropriate

This architecture trades some conversational freedom for clearer control.

That trade is appropriate here because the project is trying to show:

- how to separate workflow authority from language generation
- how to keep facts tool-grounded
- how to make risky cases inspectable
- how to evaluate an AI assistant on more than fluency

For AI engineers, the value is the control boundary. For recruiters and hiring managers, the value is that the repository shows product judgment as well as implementation work.

## Current scope

The public demo implements or exposes:

- deterministic text conversation orchestration
- synthetic customer, offer, collection, and policy data
- simulated Human Escalation tickets and review traces
- Streamlit demo and evaluation surfaces
- a browser voice-room prototype with a FastAPI backend
- optional LLM, RAG, and agent layers behind feature flags
- prototype voice and streaming layers that still use the same governed core

The public demo does not include:

- real customer data
- banking or CRM integration
- live collections operations
- legal advice
- production identity, auth, or compliance operations

## What to read next

- [02 Architecture](./02_architecture.md) for the end-to-end governed workflow
- [03 Usage](./03_usage.md) for the fastest way to test the demo
- [04 Evaluation](./04_evaluation.md) for evidence and current limits

---

Previous: [Documentation index](./README.md)
Next: [02 Architecture](./02_architecture.md)
