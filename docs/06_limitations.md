# 06 Limitations and Next Steps

[Back to documentation index](./README.md)

## Current boundaries

The project is strongest as a governed AI architecture demo. It is intentionally narrower than a production fintech product.

## Capability status at a glance

| Area | Current status | Boundary |
| --- | --- | --- |
| Text control plane | Implemented | Runs on synthetic data with deterministic workflow and tool calls. |
| Human escalation | Simulated | Creates ticket-like results and review traces, not a real support handoff. |
| Voice input and output | Implemented as demo adapters | Uses the governed text core; it is not a production voice stack. |
| Streaming transcription | Prototype | Present in the repo, but evidence is still narrow and partly simulated. |
| Streaming Conversation | Prototype | Final-transcript boundaries and latency hooks exist, but the media path is still experimental. |
| Barge-in | Prototype | Manual or prototype interruption behavior exists; it is not a production duplex implementation. |
| LiveKit browser room | Prototype | Good for a synthetic demo surface, not proof of production room operations. |
| Optional LLM and RAG | Optional | Feature-flagged helpers with fallback behavior, not required for the governed baseline. |
| Open-source voice provider benchmarking | Partial | Benchmark adapters exist, but public evidence remains limited and uneven across providers. |

## Evidence limitations

- Public data is synthetic.
- The checked-in output artifacts are useful for workflow and trace review, but they are not production benchmarking evidence.
- Streaming and latency results are still influenced by mocks, harness timing, or constrained local environments.
- Public screenshots are checked in, but they are generated from mocked synthetic demo paths rather than live customer usage.

## What remains out of scope

The repository does not claim:

- real customer data handling
- real banking or CRM integrations
- regulated collections operations
- legal advice
- production security, tenancy, audit storage, or incident response
- broad human evaluation across real users and real audio conditions

## Practical next steps

The most valuable next work, without changing the architectural philosophy, would be:

- broader public evidence for evaluation across more live environments
- stronger voice and streaming measurements on normal local or hosted environments
- clearer benchmark outputs for optional STT and TTS providers
- more complete deployment hardening for synthetic public demos

The main principle that should not change is the control boundary: workflow, facts, guardrails, and escalation stay outside the language model.

---

Previous: [05 Deployment](./05_deployment.md)  
Next: [Documentation index](./README.md)
