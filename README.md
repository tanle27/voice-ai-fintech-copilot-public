# Voice AI Fintech Copilot

Fintech sales and collections assistants have a narrow tolerance for error. A fluent chatbot can still invent balances, mishandle hardship or legal requests, or continue an automated flow when a case should move to a person.

Voice AI Fintech Copilot is a synthetic-data demo of a governed assistant for those conversations. The repository keeps workflow in a deterministic orchestrator, retrieves facts through approved tools, applies guardrails before customer-facing output, and simulates Human Escalation for sensitive cases. Voice, policy retrieval, and LLM response generation are layered on top of that control plane rather than allowed to own business logic.

## What the repository demonstrates

| Capability | Status | Verified scope |
| --- | --- | --- |
| Conversation orchestrator | Implemented | `src/conversation/orchestrator.py` runs intent classification, risk detection, state transition checks, tool calls, memory updates, response generation, and output guardrails. |
| State machine | Implemented | Deterministic sales, collections, summary, and escalation transitions are defined in the conversation state layer and enforced before responses are returned. |
| Approved tool access | Implemented | Synthetic customer, offer, collection, policy, summary, and escalation data are retrieved through tool modules rather than directly by the LLM. |
| Synthetic datasets | Implemented | The demo uses synthetic CSV and Markdown data only. No real customer data or banking integration is included. |
| Guardrails | Implemented | Input risk checks, output validation, and safe fallback behavior are part of the orchestrated turn path. |
| Human escalation | Simulated | The system creates structured escalation-ticket results and review traces. It does not contact a real support team. |
| Evaluation runners | Implemented | The repository includes deterministic and voice-related evaluation runners plus checked-in synthetic outputs. |
| Evaluation dashboard | Implemented | Streamlit pages render evaluation and human-review views for local inspection. |
| Voice input and output | Implemented as demo adapters | STT/TTS wrappers and Streamlit/browser demo flows call the same governed text copilot. |
| Streaming transcription | Prototype | Streaming STT and Streaming Conversation layers are present, but they are still prototype-grade and partially simulated. |
| LiveKit browser room | Prototype | FastAPI session/token endpoints and a browser room exist for a synthetic public demo path. |
| Policy retrieval | Optional | RAG is feature-flagged and can use local BM25 retrieval or an optional vector-store path. |
| LLM response generation | Optional | LLM output is feature-flagged, schema-constrained, and falls back to templates on failure. |
| Public demo deployment | Implemented for synthetic demo use | Frontend and backend entry points exist for Vercel/Render or Railway style deployment, with public-demo safety controls. |

## Start here

For most readers, the six documents below are the authoritative public path through the project.

1. [01 Overview and Rationale](./docs/01_overview_and_rationale.md)
2. [02 Architecture](./docs/02_architecture.md)
3. [03 Usage](./docs/03_usage.md)
4. [04 Evaluation](./docs/04_evaluation.md)
5. [05 Deployment](./docs/05_deployment.md)
6. [06 Limitations and Next Steps](./docs/06_limitations.md)

## High-level architecture

![Voice AI Fintech Copilot Demo Mode landing page](./docs/images/screenshots/landing-home-desktop.png)

The public demo opens with synthetic-data disclosure, guided scenario cards, and a non-technical voice conversation entry point.

```mermaid
flowchart TB
    Browser[Browser] --> Frontend[Frontend]
    Frontend --> StreamingVoice[Streaming Voice Layer]
    StreamingVoice --> Orchestrator[Conversation Orchestrator]
    Orchestrator --> Intent[Intent Classification]
    Intent --> StateMachine[State Machine]
    StateMachine --> ToolCalling[Tool Calling]
    ToolCalling --> RAG[RAG]
    RAG --> Guardrails[Guardrails]
    Guardrails --> LLM[LLM]
    LLM --> TTS[TTS]
    TTS --> FrontendAudio[Frontend Audio]

    LiveKit[LiveKit] -.-> StreamingVoice
    OpenAI[OpenAI] -.-> LLM
    OpenAI -.-> TTS
    SyntheticDataset[Synthetic Dataset] -.-> ToolCalling
    SyntheticDataset -.-> RAG
```

Source asset: [high-level-architecture.mmd](./docs/images/diagrams/high-level-architecture.mmd)

The important architectural choice is simple: models help with language and optional retrieval, while the system keeps control of workflow, facts, safety checks, and escalation.

## Where to explore

- Read [03 Usage](./docs/03_usage.md) for the quickest demo path.
- Read [04 Evaluation](./docs/04_evaluation.md) for the strongest implementation evidence.
- Read [05 Deployment](./docs/05_deployment.md) for the synthetic public-demo topology.

Public screenshots are checked in under `docs_public/images/screenshots/`. The strongest public evidence is the architecture documentation, captured demo surfaces, and checked-in synthetic evaluation outputs.

Maintainer-oriented supplementary notes:

- [diagram_inventory.md](./docs/diagram_inventory.md)
- [documentation_qa_report.md](./docs/documentation_qa_report.md)
- [screenshot_capture_plan.md](./docs/screenshot_capture_plan.md)
- [screenshot_inventory.md](./docs/screenshot_inventory.md)

## Boundary

This is a synthetic technical demo. It does not provide financial advice, legal advice, lending decisions, collections action, or real customer support operations.
