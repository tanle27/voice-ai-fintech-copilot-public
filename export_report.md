# Public Release Export Report

Review date: 2026-07-23

This report describes the sanitized staging area created at `public_release/` from the private engineering repository. Original source files were not moved, deleted, or modified by this export step.

## Copied files

Total staged files, excluding this report: `242`.

### Repository root and support files

- `.env.example`
- `.gitignore`
- `CHANGELOG.md`
- `CONTRIBUTING.md`
- `LICENSE`
- `Makefile`
- `README.md`
- `SECURITY.md`
- `app.py`
- `docker-compose.yml`
- `render.yaml`
- `requirements-voice-oss.txt`
- `requirements.txt`

### GitHub workflow files

- `.github/workflows/ci.yml`

### Frontend files

- `frontend/livekit-room/.gitignore`
- `frontend/livekit-room/app/globals.css`
- `frontend/livekit-room/app/layout.tsx`
- `frontend/livekit-room/app/page.tsx`
- `frontend/livekit-room/components/ui.tsx`
- `frontend/livekit-room/next-env.d.ts`
- `frontend/livekit-room/next.config.js`
- `frontend/livekit-room/package-lock.json`
- `frontend/livekit-room/package.json`
- `frontend/livekit-room/playwright.config.js`
- `frontend/livekit-room/tests/docs-screenshots.spec.js`
- `frontend/livekit-room/tsconfig.json`
- `frontend/livekit-room/vercel.json`

### Backend helper files

- `backend/README.md`

### Streamlit files

- `app.py`
- `app/__init__.py`
- `app/pages/01_chat_demo.py`
- `app/pages/02_customer_profile.py`
- `app/pages/03_evaluation_dashboard.py`
- `app/pages/04_human_review_queue.py`
- `app/streamlit_app.py`
- `app/ui_sections.py`

### Source files

- `src/__init__.py`
- `src/agents/__init__.py`
- `src/agents/agent_router.py`
- `src/agents/base_agent.py`
- `src/agents/collections_agent.py`
- `src/agents/compliance_agent.py`
- `src/agents/sales_agent.py`
- `src/agents/summary_agent.py`
- `src/agents/supervisor_agent.py`
- `src/barge_in/__init__.py`
- `src/barge_in/barge_in_orchestrator.py`
- `src/barge_in/barge_in_session.py`
- `src/barge_in/interruption_detector.py`
- `src/barge_in/playback_controller.py`
- `src/config/__init__.py`
- `src/config/settings.py`
- `src/conversation/__init__.py`
- `src/conversation/intent_classifier.py`
- `src/conversation/memory.py`
- `src/conversation/orchestrator.py`
- `src/conversation/response_generator.py`
- `src/conversation/state_machine.py`
- `src/conversation/states.py`
- `src/data/__init__.py`
- `src/data/data_loader.py`
- `src/data/generate_synthetic_data.py`
- `src/evaluation/__init__.py`
- `src/evaluation/agent_eval_runner.py`
- `src/evaluation/barge_in_eval.py`
- `src/evaluation/eval_metrics.py`
- `src/evaluation/eval_report.py`
- `src/evaluation/eval_runner.py`
- `src/evaluation/livekit_voice_eval.py`
- `src/evaluation/llm_rag_eval_runner.py`
- `src/evaluation/realtime_voice_eval.py`
- `src/evaluation/streaming_conversation_eval.py`
- `src/evaluation/streaming_latency_eval.py`
- `src/evaluation/streaming_stt_eval.py`
- `src/evaluation/voice_eval_runner.py`
- `src/guardrails/__init__.py`
- `src/guardrails/input_guardrails.py`
- `src/guardrails/output_guardrails.py`
- `src/guardrails/policy_checks.py`
- `src/livekit_backend/__init__.py`
- `src/livekit_backend/api.py`
- `src/livekit_backend/contracts.py`
- `src/livekit_backend/copilot_adapter.py`
- `src/livekit_backend/public_demo.py`
- `src/livekit_backend/sessions.py`
- `src/livekit_backend/token_service.py`
- `src/livekit_backend/voice_agent_worker.py`
- `src/livekit_backend/worker_app.py`
- `src/llm/__init__.py`
- `src/llm/client.py`
- `src/llm/llm_response_generator.py`
- `src/llm/prompts.py`
- `src/rag/__init__.py`
- `src/rag/bm25_store.py`
- `src/rag/chunker.py`
- `src/rag/document_loader.py`
- `src/rag/retriever.py`
- `src/rag/vector_store.py`
- `src/realtime_voice/__init__.py`
- `src/realtime_voice/chunk_buffer.py`
- `src/realtime_voice/latency_tracker.py`
- `src/realtime_voice/realtime_orchestrator.py`
- `src/realtime_voice/session.py`
- `src/realtime_voice/turn_detector.py`
- `src/streaming/__init__.py`
- `src/streaming/partial_transcript.py`
- `src/streaming/stream_metrics.py`
- `src/streaming/stream_pipeline.py`
- `src/streaming/stream_session.py`
- `src/streaming/turn_detector.py`
- `src/streaming_voice/__init__.py`
- `src/streaming_voice/audio_chunk.py`
- `src/streaming_voice/partial_transcript.py`
- `src/streaming_voice/stream_session.py`
- `src/streaming_voice/streaming_orchestrator.py`
- `src/streaming_voice/streaming_stt.py`
- `src/streaming_voice/turn_detector.py`
- `src/tools/__init__.py`
- `src/tools/collection_tools.py`
- `src/tools/customer_tools.py`
- `src/tools/escalation_tools.py`
- `src/tools/nba_tools.py`
- `src/tools/offer_tools.py`
- `src/tools/policy_tools.py`
- `src/tools/summary_tools.py`
- `src/utils/__init__.py`
- `src/utils/ids.py`
- `src/utils/logger.py`
- `src/voice/__init__.py`
- `src/voice/audio_io.py`
- `src/voice/formatting.py`
- `src/voice/stt.py`
- `src/voice/tts.py`
- `src/voice/voice_orchestrator.py`
- `src/voice_benchmark/__init__.py`
- `src/voice_benchmark/base.py`
- `src/voice_benchmark/contracts.py`
- `src/voice_benchmark/factory.py`
- `src/voice_benchmark/metrics.py`
- `src/voice_benchmark/openai_baseline_runner.py`
- `src/voice_benchmark/speech_native_benchmark_runner.py`
- `src/voice_benchmark/speech_native_providers.py`
- `src/voice_benchmark/stt_providers.py`
- `src/voice_benchmark/tts_providers.py`

### Test files

- `tests/test_agent_eval_runner.py`
- `tests/test_agent_router.py`
- `tests/test_barge_in.py`
- `tests/test_barge_in_eval.py`
- `tests/test_collection_tools.py`
- `tests/test_customer_tools.py`
- `tests/test_data_loader.py`
- `tests/test_escalation_tools.py`
- `tests/test_eval_runner.py`
- `tests/test_guardrails.py`
- `tests/test_livekit_backend.py`
- `tests/test_livekit_voice_agent_worker.py`
- `tests/test_livekit_voice_eval.py`
- `tests/test_livekit_worker_app.py`
- `tests/test_llm_rag_eval_runner.py`
- `tests/test_llm_response_generator.py`
- `tests/test_memory.py`
- `tests/test_offer_tools.py`
- `tests/test_openai_baseline_runner.py`
- `tests/test_orchestrator_llm.py`
- `tests/test_policy_rag.py`
- `tests/test_policy_tools.py`
- `tests/test_realtime_voice.py`
- `tests/test_realtime_voice_eval.py`
- `tests/test_response_generator.py`
- `tests/test_scenario_scripts.py`
- `tests/test_speech_native_benchmark_runner.py`
- `tests/test_state_machine.py`
- `tests/test_streaming_conversation.py`
- `tests/test_streaming_conversation_eval.py`
- `tests/test_streaming_stt_eval.py`
- `tests/test_streaming_voice.py`
- `tests/test_voice.py`
- `tests/test_voice_benchmark.py`
- `tests/test_voice_eval_runner.py`

### Synthetic data and policy files

- `data/policies/collections_tone.md`
- `data/policies/debt_dispute.md`
- `data/policies/hardship_handling.md`
- `data/policies/no_legal_advice.md`
- `data/policies/privacy_contact.md`
- `data/policies/sales_disclosure.md`
- `data/policies/sales_pressure.md`
- `data/synthetic/01_customers.csv`
- `data/synthetic/02_loans.csv`
- `data/synthetic/03_offers.csv`
- `data/synthetic/04_payments.csv`
- `data/synthetic/05_collection_cases.csv`
- `data/synthetic/06_policies.csv`
- `data/synthetic/07_conversation_scenarios.csv`
- `data/synthetic/08_escalation_rules.csv`
- `data/synthetic/09_next_best_actions.csv`
- `data/synthetic/10_evaluation_cases.csv`
- `data/synthetic/11_multiturn_evaluation_cases.csv`
- `data/synthetic/12_llm_rag_evaluation_cases.csv`
- `data/synthetic/13_agent_evaluation_cases.csv`
- `data/synthetic/14_streaming_conversation_cases.csv`
- `data/synthetic/14_voice_evaluation_cases.csv`
- `data/voice_benchmark/12_speech_native_cases.csv`
- `data/voice_benchmark/audio_samples/.gitkeep`
- `data/voice_benchmark/reference_transcripts.csv`
- `data/voice_benchmark/voice_test_cases.csv`

### Public documentation files

- `docs/01_overview_and_rationale.md`
- `docs/02_architecture.md`
- `docs/03_usage.md`
- `docs/04_evaluation.md`
- `docs/05_deployment.md`
- `docs/06_limitations.md`
- `docs/README.md`
- `docs/diagram_inventory.md`
- `docs/diagrams/conversation_flow.mmd`
- `docs/diagrams/deployment.mmd`
- `docs/diagrams/evaluation_pipeline.mmd`
- `docs/diagrams/guardrails.mmd`
- `docs/diagrams/high_level_architecture.mmd`
- `docs/diagrams/state_machine.mmd`
- `docs/diagrams/tool_calling.mmd`
- `docs/diagrams/voice_pipeline.mmd`
- `docs/documentation_qa_report.md`
- `docs/images/diagrams/conversation-flow.mmd`
- `docs/images/diagrams/deployment-architecture.mmd`
- `docs/images/diagrams/evaluation-pipeline.mmd`
- `docs/images/diagrams/guardrails-and-human-escalation.mmd`
- `docs/images/diagrams/high-level-architecture.mmd`
- `docs/images/diagrams/state-machine.mmd`
- `docs/images/diagrams/tool-calling-architecture.mmd`
- `docs/images/diagrams/voice-processing-pipeline.mmd`
- `docs/images/screenshots/active-voice-conversation.png`
- `docs/images/screenshots/architecture-page.png`
- `docs/images/screenshots/evaluation-dashboard.png`
- `docs/images/screenshots/human-escalation-hardship.png`
- `docs/images/screenshots/human-review-queue.png`
- `docs/images/screenshots/landing-home-desktop.png`
- `docs/images/screenshots/mobile-demo-view.png`
- `docs/images/screenshots/multi-turn-sales-conversation.png`
- `docs/images/screenshots/scenario-selection-guided-demo.png`
- `docs/images/screenshots/technical-view-trace.png`
- `docs/screenshot_capture_plan.md`
- `docs/screenshot_inventory.md`

### Asset placeholder files

- `assets/README.md`

## Excluded files

- `.env` and any populated local credential files
- `.git/` and all private repository history
- `docs/` private engineering notes, planning docs, implementation diaries, build logs, testing logs, and lessons learned
- `internal/` release-planning manifest and private release notes
- `docs_public.zip` generated archive artifact
- `data/outputs/` runtime logs, generated evaluation outputs, audit JSONL, and generated voice audio
- `data/models/` local model/checkpoint cache
- `data/vector_store/` local vector-store artifacts
- `data/voice_benchmark/audio_samples/*.mp3` generated benchmark audio fixtures; only `.gitkeep` was staged
- `frontend/livekit-room/node_modules/` frontend dependency cache
- `frontend/livekit-room/.next/` generated Next.js build output
- `frontend/livekit-room/test-results/` transient Playwright output
- `.venv/`, `.venv-*`, `venv/`, and `env/` local virtual environments
- `logs/` local runtime logs
- `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `.mypy_cache/`, `.DS_Store`, and bytecode/cache files

## Sanitized files

- `README.md`: copied from the curated public docs index and adjusted so links/images resolve from the public repo root through `docs/`.
- `.gitignore`: created for the public repo to exclude credentials, caches, model files, generated outputs, local environments, and build artifacts.
- `.env.example`: included with placeholder credentials and local-development defaults only; `.env` was not copied.
- `docs/`: copied from `docs_public/`; public screenshots and diagrams remain repository-relative.
- `backend/README.md`: added as a public pointer to the FastAPI backend entry points in `src/livekit_backend/` without duplicating backend code.
- `CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md`, and `LICENSE`: added with public-demo safety boundaries.
- `.github/workflows/ci.yml`: added to run Python tests and frontend build checks without secrets.

## Unresolved risks

- This staging area has not been initialized as a separate Git repository yet. Before publishing, create a new clean public repo rather than pushing private history.
- A full Git-history secret scan cannot be satisfied by copying files alone. If any private history may become public, rotate credentials and use a history-aware secret scanner first.
- Synthetic data was staged as public-safe based on filenames and project intent; perform a final human review of CSV values before publishing.
- Public screenshots are generated from mocked synthetic demo flows. They are suitable for documentation but should not be described as production usage evidence.
- Voice benchmark audio fixtures were excluded. If audio evidence is needed publicly, regenerate or review each sample for synthetic provenance before adding it.
- `app/` is included at the public repo root in addition to the requested `backend/` folder because the existing Streamlit imports depend on the original `app.*` module path.
- The public `docs/` folder includes maintainer-oriented QA/inventory notes. They are safe but optional if the final public repo should be more recruiter-focused.

## Validation performed

- Checked Markdown links and image references inside `public_release/`: passed.
- Checked for `.env`, `.DS_Store`, Python bytecode, audio fixtures, zip files, generated outputs, model caches, vector stores, `node_modules`, `.next`, and Playwright `test-results`: passed after cleanup.
- Checked for known absolute personal paths and obvious API-key patterns in staged files: no blocking matches found.
- Confirmed `data/voice_benchmark/audio_samples/` contains only `.gitkeep` in the staging area.

