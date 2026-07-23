# Contributing

This repository is a public portfolio demo of a synthetic Voice AI Fintech Copilot. Contributions should preserve the project boundary: no real customer data, no real banking actions, and no financial or legal advice.

## Local setup

1. Create a Python virtual environment.
2. Install `requirements.txt`.
3. Install frontend dependencies in `frontend/livekit-room/`.
4. Copy `.env.example` to `.env` locally and fill only your own local credentials.
5. Run the tests before opening a pull request.

## Contribution rules

- Use synthetic data only.
- Do not commit secrets, tokens, API keys, customer identifiers, generated model files, vector stores, or runtime outputs.
- Keep guardrails, state validation, and escalation checks explicit.
- Keep paid API calls mocked in tests unless a test is explicitly marked as a local manual check.
- Update public documentation when behavior or setup changes.

## Validation

Recommended checks:

```bash
make test
cd frontend/livekit-room
npm run test
```
