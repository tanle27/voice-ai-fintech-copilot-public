# Screenshot Capture Plan

This plan defines the public screenshots to capture from the current browser frontend for the authoritative documentation set.

Use synthetic scenarios only. Do not show raw tokens, secrets, demo passwords, backend URLs, or collapsed raw JSON unless a screenshot explicitly targets Technical View.

## Current automation status

A deterministic Playwright-based screenshot script exists in:

- `frontend/livekit-room/tests/docs-screenshots.spec.js`

It uses mocked backend responses, avoids microphone use, avoids paid APIs, and targets the screenshots in this plan.

The screenshot workflow has been run successfully with normal local browser-launch permissions.

Practical consequence:

- screenshots are now available under `docs_public/images/screenshots/`
- if Chromium is blocked by a restricted sandbox, run the workflow from a normal local terminal or an approved browser-launch context

## Required screenshots

### 1. Landing or home

- Filename: `landing-home-desktop.png`
- Route or page: `/`
- Application state: Demo Mode loaded, no session started yet
- Scenario to select: none yet
- Exact test input: none
- Expected visible result:
  - concise project framing
  - compact synthetic-data disclaimer
  - primary navigation
  - guided scenario entry points
- Browser viewport: desktop `1440x1000`
- Technical View open: `No`
- Sensitive or technical information to hide:
  - no technical drawer
  - no password value
- Target public document and section: `README.md`
- Proposed caption: `The browser-based demo opens in a reviewer-friendly mode with synthetic-data disclosure and guided scenario entry points.`

### 2. Scenario selection

- Filename: `scenario-selection-guided-demo.png`
- Route or page: `/`
- Application state: Demo Mode, Guided Demo selected, scenario cards in focus
- Scenario to select: `Ưu đãi khoản vay`
- Exact test input: none
- Expected visible result:
  - guided vs free conversation control
  - selected scenario highlighted
  - scenario description and use-case label visible
- Browser viewport: desktop `1440x1000`
- Technical View open: `No`
- Sensitive or technical information to hide:
  - no technical trace
- Target public document and section: `03_usage.md`
- Proposed caption: `Guided Demo gives a non-technical reviewer a clear way to start a synthetic sales, collections, or escalation conversation.`

### 3. Active voice conversation

- Filename: `active-voice-conversation.png`
- Route or page: `/`
- Application state: Demo Mode, one completed voice turn
- Scenario to select: `Ưu đãi khoản vay`
- Exact test input: `Tôi có khoản vay nào phù hợp không?`
- Expected visible result:
  - current voice status card
  - one user message and one assistant response
  - assistant audio playback area
- Browser viewport: desktop `1440x1000`
- Technical View open: `No`
- Sensitive or technical information to hide:
  - no raw trace
  - no session IDs if avoidable
- Target public document and section: `02_architecture.md`
- Proposed caption: `The voice interface records a short turn, transcribes it, and returns a governed assistant response with playable audio.`

### 4. Multi-turn conversation

- Filename: `multi-turn-sales-conversation.png`
- Route or page: `/`
- Application state: Demo Mode, Guided Demo, after multiple successful turns
- Scenario to select: `Ưu đãi khoản vay`
- Exact test input:
  1. `Tôi có khoản vay nào phù hợp không?`
  2. `Cho tôi biết thêm về lãi suất và kỳ hạn.`
  3. `Bạn có thể giải thích thêm ưu đãi này không?`
- Expected visible result:
  - transcript is the main visual focus
  - scenario progress visible
  - multiple alternating user and assistant chat bubbles
- Browser viewport: desktop `1440x1000`
- Technical View open: `No`
- Sensitive or technical information to hide:
  - no technical drawer
  - no latency internals
- Target public document and section: `03_usage.md`
- Proposed caption: `Guided multi-turn conversations show the assistant staying inside a bounded sales workflow instead of behaving like an open-ended chatbot.`

### 5. Human Escalation

- Filename: `human-escalation-hardship.png`
- Route or page: `/`
- Application state: Demo Mode, escalation triggered
- Scenario to select: `Khó khăn tài chính`
- Exact test input:
  1. `Tôi mất việc rồi, tháng này không trả được.`
  2. `Tôi muốn gặp nhân viên hỗ trợ.`
- Expected visible result:
  - escalation status visible
  - assistant response indicating human support or handoff
  - transcript showing sensitive-case handling
- Browser viewport: desktop `1440x1000`
- Technical View open: `No`
- Sensitive or technical information to hide:
  - no raw escalation payload
  - no internal policy IDs
- Target public document and section: `02_architecture.md` or `04_evaluation.md`
- Proposed caption: `Sensitive hardship cases move into a human-support path instead of continuing the normal automated flow.`

### 6. Technical View

- Filename: `technical-view-trace.png`
- Route or page: `/`
- Application state: Technical View selected after one completed guided conversation turn
- Scenario to select: `Nhắc thanh toán`
- Exact test input:
  1. `Tôi bị trễ thanh toán rồi, cần làm gì?`
  2. `Hiện tôi đang nợ bao nhiêu?`
- Expected visible result:
  - grouped panels for conversation state, routing, tools, guardrails, memory, and latency
  - raw JSON kept collapsed
- Browser viewport: desktop `1440x1000`
- Technical View open: `Yes`
- Sensitive or technical information to hide:
  - keep raw JSON collapsed
  - keep redacted token/password fields out of frame
- Target public document and section: `04_evaluation.md`
- Proposed caption: `Technical View exposes the governed trace for engineering review while keeping raw payloads collapsed.`

### 7. Evaluation dashboard

- Filename: `evaluation-dashboard.png`
- Route or page: `/`
- Application state: `Evaluation` view selected
- Scenario to select: none
- Exact test input: none
- Expected visible result:
  - evaluation summary header
  - metric cards
  - readable summary rows
- Browser viewport: desktop `1440x1000`
- Technical View open: `No`
- Sensitive or technical information to hide:
  - no debug payloads
- Target public document and section: `04_evaluation.md`
- Proposed caption: `The evaluation dashboard summarizes workflow, safety, escalation, and voice checks in one reviewer-facing surface.`

### 8. Human review queue

- Filename: `human-review-queue.png`
- Route or page: `/`
- Application state: `Review Queue` view selected
- Scenario to select: none required, but capture after at least one escalation if possible
- Exact test input:
  - optional prior setup: `Tôi mất việc rồi, tháng này không trả được.`
- Expected visible result:
  - Human Review Queue header
  - visible explanation that escalated cases are routed for follow-up
- Browser viewport: desktop `1440x1000`
- Technical View open: `No`
- Sensitive or technical information to hide:
  - no raw trace
  - no IDs beyond synthetic labels
- Target public document and section: `04_evaluation.md`
- Proposed caption: `Escalated conversations are surfaced as structured review work rather than hidden behind a generic fallback.`

### 9. Architecture page

- Filename: `architecture-page.png`
- Route or page: `/`
- Application state: `Architecture` view selected
- Scenario to select: none
- Exact test input: none
- Expected visible result:
  - architecture page header
  - simplified architecture flow
  - plain-language explanation
- Browser viewport: desktop `1440x1000`
- Technical View open: `No`
- Sensitive or technical information to hide:
  - no technical trace drawer
- Target public document and section: `02_architecture.md`
- Proposed caption: `The architecture view explains the governed AI stack in product language before the reader dives into deeper technical detail.`

### 10. Mobile view

- Filename: `mobile-demo-view.png`
- Route or page: `/`
- Application state: Demo Mode with one completed guided turn
- Scenario to select: `Ưu đãi khoản vay`
- Exact test input: `Tôi có khoản vay nào phù hợp không?`
- Expected visible result:
  - compact disclaimer
  - reachable voice control
  - readable transcript in a single-column layout
- Browser viewport: mobile `390x844`
- Technical View open: `No`
- Sensitive or technical information to hide:
  - no technical sections
  - no raw debug state
- Target public document and section: `03_usage.md` or `README.md`
- Proposed caption: `The public demo remains usable on mobile, with compact guidance and accessible voice controls.`
