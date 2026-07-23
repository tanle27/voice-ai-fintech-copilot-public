# Screenshot Inventory

Review date: 2026-07-23

## Summary

- Screenshot directory checked: `docs_public/images/screenshots/`
- Files found: `10`
- Files expected from `docs_public/screenshot_capture_plan.md`: `10`
- Filename mismatches found: `0`
- Oversized PNG files optimized: `0`
- Screenshots needing capture: `0`

All current screenshots were generated from mocked synthetic demo paths. They do not expose secrets, real customer data, LiveKit tokens, API keys, or real account identifiers.

## Inventory

| Filename | Dimensions | Size | Intended document | Status | Reason |
| --- | --- | --- | --- | --- | --- |
| `landing-home-desktop.png` | `1440x2345` | `412K` | `README.md` | `approved` | Clear public entry point with synthetic-data disclosure and scenario cards. |
| `scenario-selection-guided-demo.png` | `1440x2345` | `412K` | `03_usage.md` | `approved` | Shows Guided Demo scenario selection without technical noise. |
| `active-voice-conversation.png` | `1440x1508` | `308K` | `02_architecture.md` | `approved` | Shows one completed voice-style turn, assistant response, and audio playback area. |
| `multi-turn-sales-conversation.png` | `1440x1508` | `348K` | `03_usage.md` | `approved` | Shows multi-turn transcript focus after guided conversation progress. |
| `human-escalation-hardship.png` | `1440x1557` | `328K` | `04_evaluation.md` | `approved` | Shows hardship escalation behavior in Demo Mode without raw payloads. |
| `technical-view-trace.png` | `1440x4241` | `644K` | `04_evaluation.md` | `approved` | Intentionally technical screenshot showing grouped trace panels; raw JSON remains collapsed. |
| `evaluation-dashboard.png` | `1440x1259` | `224K` | `04_evaluation.md` | `approved` | Shows evaluation summary and readable metric hierarchy. |
| `human-review-queue.png` | `1440x1041` | `176K` | `04_evaluation.md` | `approved` | Shows synthetic escalations surfaced as review work. |
| `architecture-page.png` | `1440x1000` | `160K` | `02_architecture.md` | `approved` | Shows product-level architecture explanation without backend internals. |
| `mobile-demo-view.png` | `390x5147` | `296K` | `03_usage.md` | `approved` | Shows responsive single-column Demo Mode on mobile. |

## Notes

1. The authoritative screenshot plan follows the consolidated public documentation set.
2. The screenshots are deterministic documentation artifacts captured with mocked backend responses.
3. PNG optimization was skipped because current file sizes are reasonable for GitHub documentation.
4. Recapture is only needed when the public frontend layout changes materially.
