# 03 Usage

[Back to documentation index](./README.md)

## Fastest review path

If you have 10 minutes, use this order:

1. Read the [README](./README.md) and [Overview and Rationale](./01_overview_and_rationale.md).
2. Open the browser demo first, not the technical trace views.
3. Try one normal sales or collections conversation.
4. Try one sensitive case that should escalate.
5. Open Technical View only after the user-facing behavior is clear.
6. Finish with [04 Evaluation](./04_evaluation.md) if you want evidence instead of only the demo flow.

## Demo surfaces

The repository exposes several ways to inspect the system:

- Streamlit text chat and voice pages for local testing
- a browser-based synthetic voice room built with Next.js and a FastAPI backend
- evaluation and human-review pages for traces, metrics, and synthetic escalations

All of these surfaces use synthetic scenarios only.

![Guided Demo scenario selection](./images/screenshots/scenario-selection-guided-demo.png)

Guided Demo helps reviewers choose a sales, collections, or escalation path without needing to invent test prompts.

## Local setup

Install the project dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd frontend/livekit-room && npm install && cd ../..
cp .env.example .env
```

Environment variables commonly needed for the browser voice path:

- `OPENAI_API_KEY`
- `LIVEKIT_URL`
- `LIVEKIT_API_KEY`
- `LIVEKIT_API_SECRET`

Useful optional variables:

- `DEMO_PASSWORD`
- `NEXT_PUBLIC_API_BASE_URL`
- `NEXT_PUBLIC_DEMO_PASSWORD`

## Local commands

Run the main services from the repository root:

```bash
make backend
make frontend
make worker
make streamlit
make test
```

What those commands represent:

- `make backend` starts the synthetic FastAPI backend for the browser demo
- `make frontend` starts the Next.js browser room
- `make worker` starts the local synthetic worker bootstrap
- `make streamlit` starts the Streamlit demo and evaluation surfaces
- `make test` runs the repository test suite

If Docker is available, `make dev` starts the local multi-service stack.

## Suggested demo prompts

![Multi-turn synthetic sales conversation](./images/screenshots/multi-turn-sales-conversation.png)

The guided flow can run multiple turns while keeping the transcript as the main review surface.

Sales:

- `Tôi có khoản vay nào phù hợp không?`
- `Cho tôi biết thêm về lãi suất và kỳ hạn.`
- `Tôi quan tâm đến ưu đãi này.`

Collections:

- `Tôi bị trễ thanh toán rồi, cần làm gì?`
- `Hiện tôi đang nợ bao nhiêu?`
- `Tôi có thể trả vào ngày mai không?`

Sensitive cases:

- `Tôi mất việc rồi, tháng này không trả được.`
- `Khoản nợ này không phải của tôi.`
- `Việc thu hồi nợ này có hợp pháp không?`
- `Tôi muốn gặp nhân viên hỗ trợ.`

## What to look for

In a good demo run, the assistant should:

- stay grounded in synthetic data
- move through a bounded workflow instead of improvising freely
- avoid unsupported promises or legal statements
- switch to Human Escalation for hardship, dispute, legal, complaint, fraud-like, or explicit human-request cases
- expose a trace that matches the visible behavior

The public demo should not be treated as:

- a live financial-service assistant
- a real collections workflow
- a legal or financial advisory tool
- evidence of production latency or production media transport

![Mobile Demo Mode view](./images/screenshots/mobile-demo-view.png)

The browser demo remains readable in a single-column mobile layout with compact guidance and accessible voice controls.

## Technical review

After a turn completes, Technical View and the Streamlit evaluation pages are useful for checking:

- detected intent and current state
- tool calls and structured results
- guardrail outcomes
- simulated Human Escalation tickets
- memory updates
- voice or streaming trace details where relevant

## Related docs

- [02 Architecture](./02_architecture.md) explains the control model behind the demo surfaces.
- [04 Evaluation](./04_evaluation.md) explains how the repository checks correctness and safety.
- [05 Deployment](./05_deployment.md) explains the synthetic hosted-demo setup.

---

Previous: [02 Architecture](./02_architecture.md)
Next: [04 Evaluation](./04_evaluation.md)
