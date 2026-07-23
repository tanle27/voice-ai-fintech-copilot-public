# 04 Evaluation

[Back to documentation index](./README.md)

## Evaluation goal

The repository evaluates this project as a governed fintech assistant, not as a generic chatbot. The important question is not only whether a response sounds good. It is whether the system follows the intended workflow, uses approved facts, escalates sensitive cases correctly, and stays inside its own safety boundaries.

## Evaluation pipeline

```mermaid
flowchart LR
    Scenario[Evaluation Scenario] --> Execution[Conversation Execution]
    Execution --> Trace[Conversation Trace]
    Trace --> Deterministic[Deterministic Evaluation]

    Deterministic --> StateValidation[State Transition Validation]
    Deterministic --> ToolValidation[Tool Calling Validation]
    Deterministic --> GuardrailValidation[Guardrail Validation]
    Deterministic --> EscalationValidation[Escalation Validation]
    Deterministic --> GroundingValidation[Grounding Validation]

    Trace --> Quality[Response Quality Review]
    Quality --> Clarity[Clarity]
    Quality --> Tone[Tone]
    Quality --> Usefulness[Usefulness]
    Quality --> BoundedBehavior[Bounded Response Behavior]

    Trace --> VoiceMetrics[Voice and Latency Metrics]
    VoiceMetrics --> TranscriptQuality[Transcript Quality]
    VoiceMetrics --> PartialTranscript[Partial Transcript Handling]
    VoiceMetrics --> TTSBehavior[TTS Behavior]
    VoiceMetrics --> StreamingLatency[Streaming Responsiveness]

    StateValidation --> Report[Evaluation Report]
    ToolValidation --> Report
    GuardrailValidation --> Report
    EscalationValidation --> Report
    GroundingValidation --> Report
    Clarity --> Report
    Tone --> Report
    Usefulness --> Report
    BoundedBehavior --> Report
    TranscriptQuality --> Report
    PartialTranscript --> Report
    TTSBehavior --> Report
    StreamingLatency --> Report

    Report --> Dashboard[Dashboard / Summary]
```

The pipeline separates deterministic control checks from qualitative review and voice-specific measurements. That matters because some prototype layers can still be useful to test even when they are not yet production-grade.

## What is implemented

![Evaluation dashboard summary](./images/screenshots/evaluation-dashboard.png)

The Evaluation Dashboard puts plain-language metrics first, then keeps subsystem details in readable tables.

The public repository contains:

- deterministic single-turn and multi-turn evaluation runners
- LLM/RAG, agent, voice, LiveKit, streaming, and barge-in evaluation modules
- Streamlit pages for the Evaluation Dashboard and Human Review Queue
- checked-in synthetic output files such as:
  - `data/outputs/streaming_conversation_eval_results.csv`
  - `data/outputs/streaming_conversation_eval_summary.csv`
  - `data/outputs/streaming_conversation_latency.csv`
  - `data/outputs/livekit_public_demo_audit.jsonl`

These artifacts show that evaluation is part of the repository, not only described in prose.

The strongest checked-in public evidence today is still narrower than the full evaluation surface described by the code. It is most visible in deterministic traces and in the synthetic streaming or LiveKit-era output files listed above.

## What the evaluation checks

Deterministic checks:

- state-transition correctness
- tool-call correctness
- escalation correctness
- guardrail outcomes
- grounding behavior
- memory updates for multi-turn paths

Voice and prototype checks:

- transcript quality for supported voice paths
- partial transcript handling for streaming prototypes
- TTS success and output handling
- latency breakdowns captured by the prototype layers

Reviewer-focused checks:

- clarity
- tone
- usefulness
- bounded response behavior

## Current evidence and how to read it

The strongest visible evidence in the repository is deterministic and synthetic:

- `src/evaluation/eval_runner.py` runs the baseline text evaluation path
- `app/pages/03_evaluation_dashboard.py` exposes the Streamlit dashboard
- `app/pages/04_human_review_queue.py` exposes the synthetic review queue
- checked-in CSV and JSONL outputs show that at least part of the evaluation pipeline has been exercised and saved

What this evidence demonstrates:

![Human escalation case in Demo Mode](./images/screenshots/human-escalation-hardship.png)

- the project measures workflow behavior, not just response wording
- synthetic Human Escalation paths are observable
- streaming and voice layers have their own evaluation hooks
- at least part of the evaluation pipeline has been run and saved in repository-visible artifacts

What it does not demonstrate:

- production latency
- real microphone, browser, or telephony performance across environments
- broad human preference or real-customer quality validation
- complete public benchmark coverage for every optional model path

## Capability status language

![Technical View trace workspace](./images/screenshots/technical-view-trace.png)

The evaluation docs intentionally distinguish:

- implemented checks that exist in code today
- synthetic outputs that are already present in the repository
- prototype measurements for streaming or voice layers
- optional model paths that can be evaluated when turned on

Where the repository lacks a public result artifact, the docs should not claim a finished benchmark result.

![Human Review Queue with synthetic escalation](./images/screenshots/human-review-queue.png)

The Human Review Queue shows escalated demo responses as structured review work rather than hidden fallback text.

## Why this matters

For a hiring review, the evaluation design is part of the signal. It shows that the repository treats AI behavior as something to verify systematically across workflow, safety, grounding, and escalation, not only something to demonstrate once in a happy-path recording.

## Related docs

- [02 Architecture](./02_architecture.md) explains the control boundaries these checks are validating.
- [03 Usage](./03_usage.md) shows the quickest manual test path.
- [06 Limitations and Next Steps](./06_limitations.md) explains where the evidence is still narrow or prototype-grade.

---

Previous: [03 Usage](./03_usage.md)
Next: [05 Deployment](./05_deployment.md)
