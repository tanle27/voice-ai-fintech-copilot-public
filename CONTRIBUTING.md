# Contributing

Thank you for taking a look at Voice AI Fintech Copilot. This is a public portfolio project, not a large community open-source program, so contributions should stay focused, small, and easy to review.

The most important project boundary is simple: use synthetic data only. Do not add real customer data, real account identifiers, real banking integrations, or financial or legal advice.

## Local Setup

1. Create and activate a Python virtual environment.
2. Install the Python dependencies:

```bash
pip install -r requirements.txt
```

3. Install the browser demo dependencies:

```bash
cd frontend/livekit-room
npm install
```

4. Copy `.env.example` to `.env` for local testing. Use only your own local API keys and never commit `.env`.

5. Start the surfaces you need:

```bash
make streamlit
make backend
make frontend
```

`make dev` starts the local Docker Compose stack when Docker is available.

## Branch and Pull Request Expectations

- Use a short, descriptive branch name such as `docs/readme-polish` or `fix/evaluation-table`.
- Keep pull requests focused on one change area.
- Explain what changed, why it changed, and how it was tested.
- Include screenshots for visible UI changes.
- Update public documentation when setup, behavior, screenshots, diagrams, or evaluation evidence changes.
- Do not include generated outputs, model caches, vector stores, local logs, or large audio/model files unless they are intentionally small public fixtures.

## Safety Rules

- Use synthetic data only.
- Do not commit secrets, tokens, API keys, customer identifiers, payment details, phone numbers, national IDs, or private logs.
- Do not weaken state validation, approved tool access, guardrails, or Human Escalation behavior.
- Keep paid API calls mocked in automated tests unless a test is clearly documented as a local manual check.
- Keep the project positioned as a prototype and portfolio demo, not as production banking software.

## Testing

Run the relevant checks before opening a pull request:

```bash
make test
```

For frontend-only changes:

```bash
cd frontend/livekit-room
npm run test
npm run build
```

If a command cannot run in your environment because optional credentials or services are missing, mention that clearly in the pull request.
