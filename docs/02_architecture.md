# 02 Architecture

[Back to documentation index](./README.md)

## System summary

At a high level, user input enters the application, the orchestrator decides how the turn should be handled, approved tools retrieve structured facts when needed, the response layer turns that context into language, and guardrails validate the result before it is returned. Sensitive cases can move into Human Escalation instead of continuing the normal flow. Voice transport is separate from that governed conversation logic.

![Active Voice AI Fintech Copilot conversation](./images/screenshots/active-voice-conversation.png)

The user-facing demo shows the governed voice path without exposing raw traces, tokens, or backend internals.

## High-level architecture

```mermaid
flowchart TB
    Browser[Browser] --> Frontend[Frontend]
    Frontend --> StreamingVoice[Streaming Voice Layer]
    StreamingVoice --> Orchestrator[Conversation Orchestrator]
    Orchestrator --> Intent[Intent Classification]
    Intent --> StateMachine[State Machine]
    StateMachine --> ToolCalling[Tool Calling]
    ToolCalling --> RAG[RAG]
    RAG --> Guardrails[Guardrails]
    Guardrails --> LLM[LLM]
    LLM --> TTS[TTS]
    TTS --> FrontendAudio[Frontend Audio]

    LiveKit[LiveKit] -.-> StreamingVoice
    OpenAI[OpenAI] -.-> LLM
    OpenAI -.-> TTS
    SyntheticDataset[Synthetic Dataset] -.-> ToolCalling
    SyntheticDataset -.-> RAG
```

The diagram shows the control boundary, not the runtime default. RAG, LLM response generation, agents, and some voice paths are optional or prototype modes. The orchestrator, state validation, approved tools, and guardrails are the stable core.

## Conversation flow

```mermaid
flowchart TB
    UserInput[User input] --> Frontend[Frontend]
    Frontend --> Orchestrator[Conversation Orchestrator]
    Orchestrator --> IntentRisk[Intent and risk detection]
    IntentRisk --> RiskDecision{Risk or escalation condition detected?}

    RiskDecision -->|Yes| HumanEscalation[Human Escalation]
    RiskDecision -->|No| ToolCall[Tool call]
    ToolCall --> StructuredResult[Structured result]
    StructuredResult --> PolicyDecision{Policy retrieval enabled and needed?}
    PolicyDecision -->|Yes| PolicyRetrieval[Optional policy retrieval]
    PolicyDecision -->|No| StateValidation[State validation]
    PolicyRetrieval --> StateValidation[State validation]
    StateValidation --> ResponseGeneration[Response generation]
    ResponseGeneration --> OutputGuardrails[Output guardrails]
    OutputGuardrails --> TextResponse[Text response]
    TextResponse --> VoiceDecision{Voice mode?}
    VoiceDecision -->|Yes| TTS[TTS]
    TTS --> User[User]
    VoiceDecision -->|No| User
```

One user turn can branch in different ways, but the important rule is stable: tools and state checks happen before a final response is delivered, and risky cases can leave the normal response path entirely.

## State machine

```mermaid
stateDiagram-v2
    [*] --> START

    START --> GREETING
    START --> NEEDS_DISCOVERY
    START --> LIGHT_IDENTITY_CHECK
    GREETING --> NEEDS_DISCOVERY
    GREETING --> LIGHT_IDENTITY_CHECK

    state "Sales Path" as SalesPath {
        NEEDS_DISCOVERY --> ELIGIBILITY_CHECK
        ELIGIBILITY_CHECK --> OFFER_EXPLANATION
        ELIGIBILITY_CHECK --> SUMMARY
        ELIGIBILITY_CHECK --> HUMAN_ESCALATION
        OFFER_EXPLANATION --> OFFER_EXPLANATION
        OFFER_EXPLANATION --> OBJECTION_HANDLING
        OFFER_EXPLANATION --> CONSENT_CAPTURE
        OBJECTION_HANDLING --> CONSENT_CAPTURE
        OBJECTION_HANDLING --> SUMMARY
        CONSENT_CAPTURE --> SUMMARY
    }

    state "Collections Path" as CollectionsPath {
        LIGHT_IDENTITY_CHECK --> COLLECTION_REMINDER
        COLLECTION_REMINDER --> REASON_COLLECTION
        REASON_COLLECTION --> REPAYMENT_OPTION
        REASON_COLLECTION --> HUMAN_ESCALATION
        REASON_COLLECTION --> COMMITMENT_CAPTURE
        REPAYMENT_OPTION --> REPAYMENT_OPTION
        REPAYMENT_OPTION --> COMMITMENT_CAPTURE
        COMMITMENT_CAPTURE --> SUMMARY
    }

    state "Shared Escalation Path" as EscalationPath {
        RISK_DETECTED --> HUMAN_ESCALATION
        HUMAN_ESCALATION --> SUMMARY
    }

    NEEDS_DISCOVERY --> RISK_DETECTED
    ELIGIBILITY_CHECK --> RISK_DETECTED
    OFFER_EXPLANATION --> RISK_DETECTED
    OBJECTION_HANDLING --> RISK_DETECTED
    CONSENT_CAPTURE --> RISK_DETECTED
    LIGHT_IDENTITY_CHECK --> RISK_DETECTED
    COLLECTION_REMINDER --> RISK_DETECTED
    REASON_COLLECTION --> RISK_DETECTED
    REPAYMENT_OPTION --> RISK_DETECTED
    COMMITMENT_CAPTURE --> RISK_DETECTED

    SUMMARY --> END
    END --> [*]
```

The state machine is the workflow authority. It keeps the demo from jumping straight to sales claims, repayment language, or summaries without going through the intended path first.

## Tool Calling Architecture

```mermaid
flowchart LR
    User[User] --> Frontend[Frontend]
    Frontend --> Orchestrator[Conversation Orchestrator]
    Orchestrator --> ToolDecision[Tool Decision]
    ToolDecision --> ApprovedTools[Approved Tools]

    ApprovedTools --> CustomerProfile[Customer Profile]
    ApprovedTools --> OfferEligibility[Offer Eligibility]
    ApprovedTools --> CollectionStatus[Collection Status]
    ApprovedTools --> PolicyRetrieval[Policy Retrieval]
    ApprovedTools --> NextBestAction[Next Best Action]
    ApprovedTools --> ConversationSummary[Conversation Summary]
    ApprovedTools --> EscalationTicket[Escalation Ticket]

    SyntheticDataset[Synthetic Dataset] --> ApprovedTools

    CustomerProfile --> StructuredResults[Structured Tool Results]
    OfferEligibility --> StructuredResults
    CollectionStatus --> StructuredResults
    PolicyRetrieval --> StructuredResults
    NextBestAction --> StructuredResults
    ConversationSummary --> StructuredResults
    EscalationTicket --> StructuredResults

    StructuredResults --> OrchestratorResponse[Conversation Orchestrator]
    OrchestratorResponse --> LLM[LLM Response Generation]
    LLM --> Guardrails[Output Guardrails]
    Guardrails --> UserResponse[User Response]
```

Approved tools are the route to business facts in the demo. The LLM can help write a response, but it does not fetch synthetic customer data directly and it does not own workflow decisions.

## Guardrails and Human Escalation

```mermaid
flowchart TB
    UserInput[User Input] --> IntentDetection[Intent Detection]
    IntentDetection --> RiskDetection[Risk Detection]
    RiskDetection --> RiskDecision{Risk or escalation condition detected?}

    RiskDecision -->|Yes| HumanEscalation[Human Escalation]
    RiskDecision -->|No| Orchestrator[Conversation Orchestrator]
    Orchestrator --> ToolExecution[Tool Execution (if required)]
    ToolExecution --> LLMCandidate[LLM Candidate Response]
    LLMCandidate --> OutputGuardrails[Output Guardrails]
    OutputGuardrails --> SafeDecision{Safe?}

    SafeDecision -->|Yes| UserResponse[User Response]
    SafeDecision -->|No| HumanEscalation

    Triggers[Possible escalation triggers:
- Hardship
- Complaint
- Fraud claim
- Identity uncertainty
- Legal request
- Unsupported financial promise
- Explicit human request
- Sensitive collection scenario]

    Triggers -.-> HumanEscalation
```

In the public demo, Human Escalation is simulated as a structured ticket-like result. That still matters architecturally because it proves the assistant can stop the normal flow instead of trying to solve every case with generated language.

## Voice processing pipeline

```mermaid
flowchart LR
    BrowserMic[Browser Microphone] --> LiveKitIn[LiveKit]
    LiveKitIn --> StreamingSTT[Streaming Speech-to-Text]
    StreamingSTT --> PartialTranscript[Partial Transcript]
    StreamingSTT --> FinalTranscript[Final Transcript]
    PartialTranscript -.-> UXOnly[UX display only]
    FinalTranscript --> Orchestrator[Conversation Orchestrator]
    Orchestrator --> ToolDecision{Approved tools required?}
    ToolDecision -->|Yes| ApprovedTools[Approved Tools]
    ApprovedTools --> LLMResponse[LLM Response]
    ToolDecision -->|No| LLMResponse
    LLMResponse --> TTS[Text-to-Speech]
    TTS --> LiveKitOut[LiveKit]
    LiveKitOut --> BrowserSpeaker[Browser Speaker]

    OpenAI[OpenAI] -.-> StreamingSTT
    OpenAI -.-> TTS
    LiveKitCloud[LiveKit Cloud] -.-> LiveKitIn
    LiveKitCloud -.-> LiveKitOut
```

Voice is an interface layer over the same governed core. Partial transcript display may improve responsiveness, but only finalized transcript text is allowed to update committed memory or trigger the main business logic path.

## Control boundaries

![Browser architecture page for the Voice AI Fintech Copilot](./images/screenshots/architecture-page.png)

The browser Architecture view gives non-technical reviewers a short product-level explanation before they inspect the deeper diagrams.

- The orchestrator owns turn handling.
- The state machine owns valid workflow transitions.
- Tools own synthetic business facts.
- Guardrails own response-safety checks.
- Human Escalation stops the normal flow for sensitive cases.
- LLM and RAG layers are optional helpers, not workflow owners.
- Voice and LiveKit layers move audio and transcript data; they do not bypass governance.

## Optional and prototype layers

- `USE_LLM` turns on schema-constrained LLM response generation with template fallback.
- `USE_RAG` turns on policy retrieval; the default local path can use BM25.
- `USE_AGENTS` turns on an advisory agent layer that still cannot change state or call tools directly.
- Voice wrappers are implemented, while streaming transcription, Streaming Conversation, and barge-in remain prototype layers with narrower evidence.

---

Previous: [01 Overview and Rationale](./01_overview_and_rationale.md)
Next: [03 Usage](./03_usage.md)
