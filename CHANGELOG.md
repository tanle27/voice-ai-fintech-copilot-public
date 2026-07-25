# Changelog

This changelog summarizes major public capability milestones. It intentionally avoids private implementation diaries and commit-by-commit history.

## v2.0 - Public Portfolio Release

- Prepared the sanitized public repository for recruiters, hiring managers, and AI engineers.
- Added polished public documentation, diagrams, screenshots, setup guidance, deployment guidance, security notes, and repository metadata.
- Included the governed conversation core, synthetic datasets, optional LLM/RAG layers, voice prototypes, LiveKit demo foundation, evaluation runners, and tests.
- Excluded private engineering notes, internal prompts, raw credentials, local environments, generated outputs, model caches, vector stores, and temporary files.

## v1.8 - Public Documentation Set

- Created the public documentation path focused on overview, architecture, usage, evaluation, deployment, and limitations.
- Added approved architecture diagrams and public screenshots.
- Ran documentation QA for links, image references, terminology, unsupported claims, and local-path exposure.

## v1.7 - Demo Mode UI

- Refined the public-facing browser demo for non-technical testers.
- Added a clearer Demo Mode, guided scenarios, compact safety messaging, Technical View separation, and responsive UI polish.
- Preserved the underlying conversation, guardrail, evaluation, and LiveKit behavior.

## v1.6 - Streaming Conversation Prototype

- Added optional streaming conversation abstractions for partial transcripts, final transcript confirmation, turn memory, and latency metrics.
- Preserved the governed conversation model: business logic runs only after a final transcript.
- Added streaming conversation evaluation cases and summary outputs.

## v1.5 - LiveKit Browser Room Prototype

- Added FastAPI backend foundations and a browser voice-room frontend for synthetic demo sessions.
- Added LiveKit token/session flow, public-demo safety controls, synthetic customer/scenario selection, and voice-agent worker foundations.
- Added LiveKit voice-room evaluation scaffolding and deployment guidance.

## v1.4 - Barge-in Prototype

- Added manual interruption handling for assistant playback simulations.
- Preserved conversation memory and guardrail checks after interruption.
- Documented Streamlit and prototype limitations rather than presenting this as production WebRTC.

## v1.3 - Streaming STT Prototype

- Added streaming STT modules for partial transcript events and final transcript confirmation.
- Added a Streaming STT demo and evaluation path.
- Kept barge-in and full-duplex voice out of scope.

## v1.2 - Near-real-time Voice Prototype

- Added turn-based real-time voice modules, latency tracking, and a Streamlit Realtime Voice Prototype.
- Used existing STT/TTS wrappers and the governed copilot orchestrator.
- Added latency evaluation for Vietnamese voice inputs.

## v1.1 - Voice Benchmark Framework

- Added voice benchmark datasets and provider abstractions.
- Benchmarked OpenAI STT/TTS paths and optional open-source provider adapters where available.
- Documented that speech-native models were challenger architectures, not replacements for the governed fintech architecture.

## v1.0 - Vietnamese Voice Layer

- Added Vietnamese voice input/output on top of the existing governed text system.
- Added STT, TTS, audio I/O, and voice orchestrator modules.
- Preserved synthetic data, state machine control, tool calling, guardrails, escalation, and evaluation.

## v0.5 - Agent Orchestration Layer

- Added a thin multi-agent planning layer behind a feature flag.
- Preserved deterministic state validation and output guardrails.
- Added agent routing traces and evaluation cases.

## v0.3 - Optional LLM and Policy Retrieval

- Added optional LLM response generation with structured context and safe template fallback.
- Added policy retrieval support with local retrieval and optional vector-store paths.
- Preserved v0.2 behavior when LLM/RAG features are disabled.

## v0.2 - Multi-turn Memory and Evaluation

- Added structured conversation memory, context-aware intent handling, improved follow-up behavior, and multi-turn evaluation.
- Added memory trace visibility in the demo app.

## v0.1 - Governed Text Copilot

- Established the deterministic text conversation baseline with synthetic data, state transitions, approved tools, rule-based responses, guardrails, and evaluation scenarios.

## Notes

All milestones use synthetic data. Prototype voice, streaming, LiveKit, optional LLM/RAG, and benchmark features should not be interpreted as production banking capabilities.
