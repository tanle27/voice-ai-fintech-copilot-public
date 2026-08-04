# Voice AI Fintech Copilot

[![CI](https://github.com/tanle/voice-ai-fintech-copilot-public/actions/workflows/ci.yml/badge.svg)](https://github.com/tanle/voice-ai-fintech-copilot-public/actions/workflows/ci.yml)

**A governed Vietnamese voice and text copilot for synthetic fintech sales, collections, and escalation conversations.**

This portfolio project demonstrates how to combine conversational AI with deterministic workflow control. The language model can help express an answer, but it does not own business state, customer facts, tool access, guardrails, or Human Escalation.

> **Synthetic demo only.** This project does not provide financial, legal, lending, collections, or customer-support advice. It uses synthetic data and is not production-ready.

## Public demo

The hosted demo is designed for a Vercel frontend, FastAPI backend, and LiveKit Cloud voice transport. The final public URL is intentionally not hard-coded until deployment is finalized. See [Deployment](./docs/05_deployment.md) for the hosting topology and required configuration.

## What this project demonstrates

| Capability | Status | What is verifiable in this repository |
| --- | --- | --- |
| Governed text conversation | Implemented | Deterministic orchestration, state validation, approved tools, memory, guardrails, and fallback responses. |
| Synthetic fintech data | Implemented | Customer, offer, collection, policy, and evaluation datasets under `data/`. |
| Human Escalation | Simulated | Sensitive cases produce structured escalation results and review traces; no real support team is contacted. |
| Vietnamese voice input/output | Implemented as demo adapters | STT and TTS wrappers feed the existing governed text copilot. |
| Streaming Conversation | Prototype | Partial/final transcript handling and latency instrumentation exist; the media path is not production streaming. |
| LiveKit browser room | Prototype | A synthetic browser voice-room path is available through the frontend and FastAPI backend. |
| Policy RAG and LLM response generation | Optional | Feature-flagged helpers with structured context and safe template fallback. |
| Evaluation | Implemented for synthetic scenarios | Deterministic, multi-turn, voice, streaming, LiveKit, and safety evaluation runners are included. |

## High-level architecture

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

The main design decision is to keep workflow authority outside the model. The orchestrator validates state, approved tools provide facts, guardrails inspect the response, and sensitive cases can move to Human Escalation. Voice and optional model services sit around that control plane.

Source: [high-level architecture Mermaid diagram](./docs/diagrams/high_level_architecture.mmd).

## Product screenshots

The screenshots show the public synthetic demo rather than an operational fintech product.

![Demo Mode landing page with synthetic-data disclosure and scenario cards](./docs/images/screenshots/landing-home-desktop.png)

*Demo Mode keeps the first interaction focused on choosing a safe, synthetic scenario.*

![Active voice conversation with transcript and assistant response](./docs/images/screenshots/active-voice-conversation.png)

*A completed turn shows the transcript and response while technical details remain optional.*

![Human escalation response for a synthetic hardship case](./docs/images/screenshots/human-escalation-hardship.png)

*Hardship is handled as a Human Escalation path instead of an unsupported repayment promise.*

![Synthetic evaluation dashboard](./docs/images/screenshots/evaluation-dashboard.png)

*The evaluation surface measures workflow and safety behavior in addition to response quality.*

## Example workflow

A typical Guided Demo sales conversation can run as several short turns:

1. The user asks whether an offer is available.
2. The assistant retrieves synthetic eligibility and offer details through approved tools.
3. The user asks a follow-up question about rate or term; the system keeps the conversation context.
4. The user expresses interest or asks for a summary; the state machine and guardrails still control the next step.

Collections and sensitive scenarios follow the same governed path. A hardship statement, debt dispute, legal question, complaint, fraud claim, or explicit human request should produce a safe response and simulated Human Escalation rather than pressure or unsupported advice.

## Evaluation highlights

Evaluation is designed around correctness and safety, not only fluent wording. The repository includes checks for:

- intent, state-transition, and approved-tool correctness
- multi-turn memory and summary behavior
- grounding and prohibited-response behavior
- escalation and output-guardrail outcomes
- STT/TTS behavior and voice latency
- partial and final transcript handling in streaming prototypes

Results and evaluation views use synthetic cases. Checked-in artifacts are useful evidence of the implemented harness, but they are not production benchmarks or broad human-quality studies. Start with [Evaluation](./docs/04_evaluation.md) and the synthetic files under `data/outputs/` when present.

## Technical stack

- Python, pytest, and Streamlit for the governed copilot, evaluation surfaces, and local demos
- FastAPI for the synthetic browser-room backend
- Next.js, React, and LiveKit Client for the browser voice-room frontend
- LiveKit Cloud as the optional voice transport for the hosted demo path
- OpenAI STT/TTS and optional LLM services through isolated adapters
- Local BM25 policy retrieval, with an optional vector-store path
- CSV and Markdown synthetic datasets for facts, policies, scenarios, and evaluation

## Quick Start

From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd frontend/livekit-room && npm install && cd ../..
cp .env.example .env
```

For the browser voice room, configure the required values in `.env`:

```text
OPENAI_API_KEY=...
LIVEKIT_URL=...
LIVEKIT_API_KEY=...
LIVEKIT_API_SECRET=...
```

Then choose the surface you want to review:

```bash
make streamlit  # text chat, voice demo, evaluation, and review queue
make backend    # FastAPI browser-room backend
make frontend   # Next.js browser voice room
make test       # pytest suite
```

`make dev` starts the local Docker Compose stack when Docker is available. See [Usage](./docs/03_usage.md) for the recommended test sequence and [Deployment](./docs/05_deployment.md) for hosted configuration. API keys and LiveKit credentials belong in environment variables only; never commit them.

## CI and Local Checks

GitHub Actions runs deterministic checks that do not require microphone access, LiveKit credentials, OpenAI credentials, or paid API calls.

The local equivalent commands are:

```bash
USE_LLM=false USE_RAG=false USE_VOICE=false USE_AGENTS=false python -m pytest
cd frontend/livekit-room
npm ci
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000 npm run test
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000 npm run build
```

The current frontend `test` script is configured as a build check. Screenshot capture and live microphone/LiveKit checks are manual review tasks, not CI requirements.

## Documentation

- [Overview and rationale](./docs/01_overview_and_rationale.md)
- [Architecture](./docs/02_architecture.md)
- [Usage and manual test path](./docs/03_usage.md)
- [Evaluation](./docs/04_evaluation.md)
- [Deployment](./docs/05_deployment.md)
- [Limitations and next steps](./docs/06_limitations.md)

The [documentation index](./docs/README.md) contains the public supporting diagrams, screenshot inventory, and documentation QA notes.

## Limitations

This repository is a portfolio and research prototype. It does not include real customer data, banking or CRM integrations, production identity and authorization, regulated collections operations, legal advice, production-grade voice transport, or a real human-support handoff. Streaming, barge-in, LiveKit room, optional LLM/RAG, and open-source voice-provider paths have narrower evidence than the deterministic text control plane.

## Roadmap

Planned work is intentionally scoped around reliability and evidence:

- improve streaming voice measurements across representative environments
- strengthen hosted synthetic-demo hardening and observability
- expand optional provider benchmarks without changing the governed control plane
- evaluate production-oriented voice transport patterns such as LiveKit/WebRTC and OpenAI Realtime API when the prototype evidence justifies it

## License

Released under the [MIT License](./LICENSE). The demo remains synthetic and non-advisory regardless of license.
