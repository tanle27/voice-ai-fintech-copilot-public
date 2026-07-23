# 05 Deployment

[Back to documentation index](./README.md)

## Deployment goal

The repository includes a deployment shape for a synthetic public demo. It is intended for review and portfolio use, not for real financial operations.

## Deployment architecture

```mermaid
flowchart LR
    Browser[Browser] --> Frontend[Vercel Frontend]
    Frontend --> Backend[FastAPI Backend]

    Backend -.-> OpenAI[OpenAI]
    Backend -.-> LiveKitCloud[LiveKit Cloud]
    Backend -.-> SyntheticDataset[Synthetic Dataset]

    Backend -.-> Worker[Background Worker]
    Backend -.-> Evaluation[Evaluation Runner]
```

This topology is deliberately simple. The browser-facing frontend is separated from the backend that holds credentials and governed conversation logic. Supporting components exist for the demo and evaluation layers, but they do not change the main control model.

## Component roles

Frontend:

- browser demo UI
- synthetic scenario selection
- transcript and assistant-response display
- public-demo disclaimer and state presentation

Backend:

- demo session creation
- LiveKit token issuance
- public-demo input checks
- access to the governed copilot

Worker:

- local or demo-oriented worker bootstrap for the LiveKit voice-agent path

Voice infrastructure:

- LiveKit Cloud for room and media transport in the browser demo path

## What is implemented versus simulated

- The repository implements frontend and backend entry points for a synthetic hosted demo.
- Public-demo safety checks are implemented in the backend path.
- The worker exists as a demo-oriented layer and local runner, not as proof of a production voice-agent deployment.
- Human support remains simulated even when the app is publicly hosted.

## Configuration categories

Backend:

- `LIVEKIT_URL`
- `LIVEKIT_API_KEY`
- `LIVEKIT_API_SECRET`
- `OPENAI_API_KEY`
- optional public-demo controls such as `DEMO_PASSWORD` and `ALLOWED_ORIGINS`

Frontend:

- `NEXT_PUBLIC_API_BASE_URL`
- optional `NEXT_PUBLIC_DEMO_PASSWORD`

## Public demo safety boundary

The hosted demo is designed to stay synthetic:

- synthetic customer IDs only
- predefined scenarios only
- rejection of likely account-like identifiers
- no public file-upload path for the browser room
- session expiry and optional rate limiting
- visible disclaimers about synthetic data and non-advisory use

These controls reduce misuse at the demo edge. They do not replace the conversation guardrails inside the orchestrator.

## What this deployment does not claim

The public deployment setup is not evidence of:

- production identity and authorization design
- regulated operational controls
- real customer support integration
- production-grade voice transport reliability
- banking, CRM, or servicing integration

## Related docs

- [03 Usage](./03_usage.md) covers local setup and review flow.
- [04 Evaluation](./04_evaluation.md) explains how the deployed behavior can still be inspected.
- [06 Limitations and Next Steps](./06_limitations.md) explains the remaining gap between this demo setup and a production system.

---

Previous: [04 Evaluation](./04_evaluation.md)
Next: [06 Limitations and Next Steps](./06_limitations.md)
