# Diagram Inventory

This inventory tracks the public Mermaid diagrams used by the authoritative documentation set.

## Summary

- Total completed diagrams found: `8`
- Standardized Mermaid assets copied into `docs_public/images/diagrams/`: `8`
- SVG assets found: `0`
- PNG assets found: `0`
- Broken Mermaid source files detected: `0`

## Authoritative public documents

The current public reading path is:

1. `README.md`
2. `01_overview_and_rationale.md`
3. `02_architecture.md`
4. `03_usage.md`
5. `04_evaluation.md`
6. `05_deployment.md`
7. `06_limitations.md`

## Inventory

| Original filename | Original path | Standardized public asset | Diagram title | What it explains | Primary public document | Primary section | Asset status | Missing or broken assets |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `high_level_architecture.mmd` | `docs_public/diagrams/high_level_architecture.mmd` | `docs_public/images/diagrams/high-level-architecture.mmd` | High-level Architecture | The top-level governed AI system: interface, orchestration, control, data, and model layers. | `README.md`, `02_architecture.md` | `## High-level architecture` | Mermaid source copied and used | No SVG render asset checked in |
| `conversation_flow.mmd` | `docs_public/diagrams/conversation_flow.mmd` | `docs_public/images/diagrams/conversation-flow.mmd` | Conversation Flow | One user turn moving through intent/risk detection, escalation branching, tools, optional policy retrieval, response generation, and optional TTS. | `02_architecture.md` | `## Conversation flow` | Mermaid source copied and used | No SVG render asset checked in |
| `state_machine.mmd` | `docs_public/diagrams/state_machine.mmd` | `docs_public/images/diagrams/state-machine.mmd` | State Machine | Governed sales, collections, escalation, summary, and end-state transitions. | `02_architecture.md` | `## State machine` | Mermaid source copied and used | No SVG render asset checked in |
| `tool_calling.mmd` | `docs_public/diagrams/tool_calling.mmd` | `docs_public/images/diagrams/tool-calling-architecture.mmd` | Tool Calling Architecture | Deterministic approved-tool access and structured results before response generation. | `02_architecture.md` | `## Tool Calling Architecture` | Mermaid source copied and used | No SVG render asset checked in |
| `guardrails.mmd` | `docs_public/diagrams/guardrails.mmd` | `docs_public/images/diagrams/guardrails-and-human-escalation.mmd` | Guardrails and Human Escalation | Safety checks, explicit escalation branching, and sensitive-case triggers. | `02_architecture.md` | `## Guardrails and Human Escalation` | Mermaid source copied and used | No SVG render asset checked in |
| `voice_pipeline.mmd` | `docs_public/diagrams/voice_pipeline.mmd` | `docs_public/images/diagrams/voice-processing-pipeline.mmd` | Voice Processing Pipeline | Streaming STT, partial/final transcript boundary, governed orchestration, and TTS playback. | `02_architecture.md` | `## Voice processing pipeline` | Mermaid source copied and used | No SVG render asset checked in |
| `evaluation_pipeline.mmd` | `docs_public/diagrams/evaluation_pipeline.mmd` | `docs_public/images/diagrams/evaluation-pipeline.mmd` | Evaluation Pipeline | Scenario execution, trace capture, deterministic checks, quality review, and reporting. | `04_evaluation.md` | `## Evaluation pipeline` | Mermaid source copied and used | No SVG render asset checked in |
| `deployment.mmd` | `docs_public/diagrams/deployment.mmd` | `docs_public/images/diagrams/deployment-architecture.mmd` | Deployment Architecture | Browser, frontend, backend, and optional support components in the public demo topology. | `05_deployment.md` | `## Deployment architecture` | Mermaid source copied and used | No SVG render asset checked in |

## Remaining asset gaps

1. The public diagram set has consistent Mermaid source assets in `docs_public/images/diagrams/`.
2. No checked-in SVG or PNG render assets exist yet.
3. GitHub Mermaid rendering is sufficient for source display, but static image derivatives would still improve portability for environments without Mermaid support.
