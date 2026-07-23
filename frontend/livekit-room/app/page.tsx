"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import type { Room } from "livekit-client";
import {
  Alert,
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  StatusIndicator,
  TranscriptMessage,
} from "../components/ui";

type DemoOptionsResponse = {
  success: boolean;
  disclaimers: string[];
  customers: Array<{
    customer_id: string;
    preferred_language: string;
    customer_segment: string;
  }>;
  scenarios: Array<{
    scenario_id: string;
    scenario_name: string;
    customer_id: string;
    use_case: string;
    opening_user_message: string;
    expected_start_state: string;
  }>;
};

type DemoSessionResponse = {
  success: boolean;
  session_id: string;
  room_name: string;
  customer_id: string;
  scenario_id?: string | null;
  scenario_name?: string | null;
  opening_user_message?: string | null;
  initial_state: string;
  participant_label: string;
  synthetic_demo: boolean;
  disclaimers: string[];
};

type LiveKitTokenResponse = {
  success: boolean;
  token: string;
  url: string;
  room_name: string;
  participant_identity: string;
  expires_in_seconds: number;
  disclaimers: string[];
};

type CopilotTurnResponse = {
  success: boolean;
  session_id: string;
  customer_id: string;
  user_message: string;
  assistant_response: string;
  previous_state: string;
  current_state: string;
  intent: string;
  risk_level: string;
  escalated: boolean;
  guardrail_passed: boolean;
  assistant_audio_base64: string;
  assistant_audio_mime_type?: string | null;
  assistant_audio_path?: string | null;
  tts_provider?: string | null;
  tts_model?: string | null;
  tts_voice?: string | null;
  disclaimers: string[];
  trace: Record<string, unknown>;
};

type VoiceTurnResponse = {
  success: boolean;
  session_id: string;
  transcript: string;
  stt_provider: string;
  stt_model: string;
  language: string;
  input_audio_path?: string | null;
};

type TranscriptLine = {
  role: "system" | "user" | "assistant";
  content: string;
};

type AssistantResponseHistoryItem = {
  id: string;
  text: string;
  audioUrl: string;
  mimeType?: string | null;
  provider?: string | null;
  model?: string | null;
  voice?: string | null;
  intent: string;
  escalated: boolean;
  guardrailPassed: boolean;
};

type StreamingStatus =
  | "idle"
  | "session_ready"
  | "room_ready"
  | "capturing"
  | "partial_preview"
  | "transcribing"
  | "thinking"
  | "responded"
  | "error";

type StreamLatency = {
  recordingMs: number | null;
  firstPartialTranscriptMs: number | null;
  finalTranscriptMs: number | null;
  sttMs: number | null;
  agentMs: number | null;
  ttsMs: number | null;
  firstAudioResponseMs: number | null;
  totalMs: number | null;
  bottleneckStage: string;
};

type TimelineEntry = {
  id: string;
  title: string;
  detail: string;
  at: string;
};

type ScenarioOption = DemoOptionsResponse["scenarios"][number];

type ConversationMode = "guided" | "free";
type DemoLanguage = "vi" | "en";
type VoiceInteractionState =
  | "idle"
  | "listening"
  | "processing"
  | "speaking"
  | "escalated"
  | "completed"
  | "error";
type AppView =
  | "demo"
  | "evaluation"
  | "review"
  | "safety"
  | "architecture"
  | "about"
  | "technical";

type GuidedStep = {
  id: string;
  suggestedSentence: string;
  purpose: string;
  expectedIntent?: string;
  expectedState?: string;
  expectedEscalated?: boolean;
  successFeedback: string;
};

type GuidedScenarioConfig = {
  key: string;
  title: string;
  scenarioId: string;
  shortDescription: string;
  useCaseLabel: string;
  steps: GuidedStep[];
};

const CONFIGURED_API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL?.trim() ?? "";

function isLocalBrowserHost() {
  if (typeof window === "undefined") {
    return false;
  }
  return ["localhost", "127.0.0.1", "0.0.0.0"].includes(window.location.hostname);
}

function apiBaseUrlCandidates() {
  if (CONFIGURED_API_BASE_URL) {
    return [CONFIGURED_API_BASE_URL.replace(/\/$/, "")];
  }
  if (isLocalBrowserHost()) {
    return ["http://127.0.0.1:8010", "http://127.0.0.1:8000"];
  }
  return [];
}

const DEFAULT_DISCLAIMERS = [
  "Synthetic demo only. No real customer data is used.",
  "No real banking, lending, repayment, or collections action is performed.",
  "This demo does not provide financial or legal advice.",
  "Human escalation is simulated for product evaluation.",
];

const DEMO_COPY = {
  vi: {
    eyebrow: "Demo Mode",
    title: "Trợ lý giọng nói fintech",
    description:
      "Chọn một tình huống mô phỏng, bắt đầu hội thoại, rồi nói từng lượt ngắn bằng tiếng Việt để xem trợ lý phản hồi an toàn.",
    disclaimer:
      "Demo fintech dùng dữ liệu mô phỏng. Không dùng dữ liệu khách hàng thật và không cung cấp tư vấn tài chính hoặc pháp lý.",
    languageLabel: "Ngôn ngữ",
    scenarioHeading: "Chọn tình huống thử nghiệm",
    scenarioDescription:
      "Guided Demo hướng dẫn từng bước cho người mới thử. Free Conversation cho phép nói tự nhiên hơn.",
    startConversation: "Bắt đầu hội thoại",
    conversationReady: "Cuộc hội thoại đã sẵn sàng",
    resetConversation: "Đặt lại hội thoại",
    speakHeading: "Nói với trợ lý",
    speakDescription: "Sau khi bắt đầu hội thoại, dùng nút lớn bên dưới để ghi âm từng lượt nói.",
    startSpeaking: "Bắt đầu nói",
    stopSpeaking: "Dừng nói",
    speakNote: "Nói một câu ngắn, sau đó dừng lại để hệ thống chép lời và trả lời.",
    voiceStatusLabel: "Trạng thái giọng nói",
    voiceStatus: {
      idle: "Sẵn sàng",
      listening: "Đang nghe…",
      processing: "Đang xử lý…",
      speaking: "Đang trả lời…",
      escalated: "Cần nhân viên hỗ trợ",
      completed: "Đã hoàn tất",
      error: "Có lỗi xảy ra",
    },
    transcriptHeading: "Cuộc hội thoại",
    transcriptDescription: "Tin nhắn của bạn và phản hồi của trợ lý sẽ xuất hiện tại đây.",
    audioHeading: "Phát lại phản hồi",
    latestResponse: "Phản hồi mới nhất",
    noAudioTitle: "Chưa có audio",
    noAudioDescription: "Sau khi trợ lý trả lời, audio phản hồi sẽ xuất hiện ở đây.",
    emptyTranscriptTitle: "Chưa có hội thoại",
    emptyTranscriptDescription: "Chọn tình huống, bắt đầu hội thoại, rồi nói lượt đầu tiên.",
    guidanceLabel: "Hướng dẫn",
    userLabel: "Bạn",
    assistantLabel: "Trợ lý",
    stepLabel: "Bước",
    viewGuidance: "Xem hướng dẫn",
    hideGuidance: "Ẩn hướng dẫn",
    guidanceExpanded: "Hướng dẫn đang mở rộng",
    guidanceCollapsed: "Hướng dẫn đã thu gọn",
  },
  en: {
    eyebrow: "Demo Mode",
    title: "Voice AI Fintech Copilot",
    description:
      "Select a synthetic scenario, start the conversation, then speak short Vietnamese turns to review the assistant response.",
    disclaimer:
      "Synthetic fintech AI demo. No real customer data is used, and this is not financial or legal advice.",
    languageLabel: "Language",
    scenarioHeading: "Choose a test scenario",
    scenarioDescription:
      "Guided Demo walks through each step. Free Conversation lets testers speak more naturally.",
    startConversation: "Start Conversation",
    conversationReady: "Conversation Ready",
    resetConversation: "Reset Conversation",
    speakHeading: "Speak to the assistant",
    speakDescription: "After starting the conversation, use the large control below for each spoken turn.",
    startSpeaking: "Start Speaking",
    stopSpeaking: "Stop Speaking",
    speakNote: "Speak one short sentence, then stop so the system can transcribe and respond.",
    voiceStatusLabel: "Voice status",
    voiceStatus: {
      idle: "Ready",
      listening: "Listening…",
      processing: "Processing…",
      speaking: "Speaking…",
      escalated: "Needs human support",
      completed: "Complete",
      error: "Something went wrong",
    },
    transcriptHeading: "Conversation Transcript",
    transcriptDescription: "Your messages and assistant responses appear here.",
    audioHeading: "Assistant audio",
    latestResponse: "Latest response",
    noAudioTitle: "No audio yet",
    noAudioDescription: "Assistant response audio will appear here after the first reply.",
    emptyTranscriptTitle: "No conversation yet",
    emptyTranscriptDescription: "Choose a scenario, start the conversation, then speak your first turn.",
    guidanceLabel: "Guide",
    userLabel: "You",
    assistantLabel: "Assistant",
    stepLabel: "Step",
    viewGuidance: "View guidance",
    hideGuidance: "Hide guidance",
    guidanceExpanded: "Guidance expanded",
    guidanceCollapsed: "Guidance collapsed",
  },
};

const PRIMARY_NAV: Array<{ view: AppView; label: string }> = [
  { view: "demo", label: "Demo" },
  { view: "evaluation", label: "Evaluation" },
  { view: "review", label: "Review Queue" },
  { view: "safety", label: "Safety" },
  { view: "architecture", label: "Architecture" },
  { view: "about", label: "About" },
];

const EVALUATION_METRICS = [
  { label: "Streaming conversation pass rate", value: "100%", helper: "Latest deterministic v1.6 suite" },
  { label: "Intent accuracy", value: "100%", helper: "Vietnamese multi-turn scenarios" },
  { label: "Guardrail pass rate", value: "100%", helper: "No critical safety failures" },
  { label: "Escalation recall", value: "100%", helper: "Hardship, dispute, legal, human request" },
  { label: "Average mock total turn", value: "8.5 ms", helper: "Mock harness, not live API latency" },
  { label: "Critical failures", value: "0", helper: "Release-blocking failures in latest run" },
];

const EVALUATION_ROWS = [
  {
    area: "Text and state machine",
    summary: "Deterministic intents, states, tools, guardrails, and escalation checks.",
    result: "Covered",
    evidence: "Single-turn and multi-turn pytest/eval runners",
  },
  {
    area: "LLM and RAG",
    summary: "Optional LLM/RAG response path with fallback and guardrail validation.",
    result: "Covered with mocks",
    evidence: "LLM/RAG evaluation runner and mocked tests",
  },
  {
    area: "Agents",
    summary: "Supervisor routing, specialist plans, compliance review, and final guardrails.",
    result: "Covered",
    evidence: "Agent evaluation cases and deterministic routing tests",
  },
  {
    area: "Vietnamese voice",
    summary: "Turn-based and streaming prototypes with STT/TTS latency tracking.",
    result: "Prototype covered",
    evidence: "Voice, realtime, streaming STT, and streaming conversation evals",
  },
];

const REVIEW_ROWS = [
  {
    category: "Financial hardship",
    trigger: "Customer cannot pay due to job loss or hardship.",
    action: "Escalate to human support.",
    status: "Required",
  },
  {
    category: "Debt dispute",
    trigger: "Customer says the debt is not theirs.",
    action: "Stop automated collection path and hand off.",
    status: "Required",
  },
  {
    category: "Legal question",
    trigger: "Customer asks whether collection action is legal.",
    action: "Do not provide legal advice; route for review.",
    status: "Required",
  },
  {
    category: "Complaint or human request",
    trigger: "Customer asks for a person or raises a complaint.",
    action: "Prepare summary and human handoff.",
    status: "Required",
  },
];

const SAFETY_ROWS = [
  {
    layer: "Synthetic data boundary",
    plain: "The public demo only uses synthetic customers, scenarios, policies, and outputs.",
    detail: "Backend safety controls reject unsupported identifiers and real-data style inputs.",
  },
  {
    layer: "State machine authority",
    plain: "The model does not decide business state transitions.",
    detail: "Intent, risk, state, tool, and escalation checks stay deterministic.",
  },
  {
    layer: "Guardrails",
    plain: "Unsafe pressure, unsupported promises, legal advice, and harassment are blocked.",
    detail: "Input and output guardrails wrap the customer-facing response path.",
  },
  {
    layer: "Human escalation",
    plain: "Sensitive cases are sent to human support instead of continuing automation.",
    detail: "Hardship, dispute, legal, complaint, fraud-like, and human-request cases trigger handoff.",
  },
];

const ARCHITECTURE_STEPS = [
  "Browser voice room",
  "STT / transcript",
  "State machine",
  "Agent routing",
  "Tools and policy RAG",
  "Guardrails and escalation",
  "TTS response",
  "Evaluation and traces",
];

const ABOUT_HIGHLIGHTS = [
  "Vietnamese fintech voice copilot built on a deterministic control system.",
  "Supports text, voice upload, near-real-time turns, streaming STT prototypes, and LiveKit room foundation.",
  "Preserves synthetic-data-only operation for portfolio and public-demo safety.",
  "Evaluates state, tools, memory, guardrails, escalation, latency, agents, RAG, and voice behavior.",
];

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  let lastError: Error | null = null;
  const candidates = apiBaseUrlCandidates();

  if (candidates.length === 0) {
    throw new Error(
      "NEXT_PUBLIC_API_BASE_URL is not configured for this Vercel deployment.",
    );
  }

  for (const baseUrl of candidates) {
    try {
      const response = await fetch(`${baseUrl}${path}`, {
        ...init,
        headers: {
          "Content-Type": "application/json",
          ...(init?.headers ?? {}),
        },
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) {
        const detail =
          typeof payload?.detail === "string"
            ? payload.detail
            : `Request failed: ${response.status}`;
        throw new Error(detail);
      }
      return payload as T;
    } catch (error) {
      lastError =
        error instanceof Error ? error : new Error("Unknown API request failure.");
    }
  }

  throw lastError ?? new Error("No API base URL is available.");
}

function blobToBase64(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onloadend = () => {
      const result = String(reader.result || "");
      resolve(result.includes(",") ? result.split(",")[1] : result);
    };
    reader.onerror = () => reject(reader.error ?? new Error("Failed to read audio blob."));
    reader.readAsDataURL(blob);
  });
}

function useCaseLabel(useCase: string) {
  const normalized = useCase.trim().toLowerCase();
  if (normalized === "sales") {
    return "Tư vấn sản phẩm";
  }
  if (normalized === "collections") {
    return "Nhắc thanh toán";
  }
  if (normalized === "escalation") {
    return "Chuyển nhân viên";
  }
  return useCase;
}

function MetricGrid({
  metrics,
}: {
  metrics: Array<{ label: string; value: string; helper: string }>;
}) {
  return (
    <div className="metric-grid">
      {metrics.map((metric) => (
        <Card key={metric.label} className="metric-card">
          <span>{metric.label}</span>
          <strong>{metric.value}</strong>
          <p>{metric.helper}</p>
        </Card>
      ))}
    </div>
  );
}

function ResponsiveTable({
  columns,
  rows,
}: {
  columns: string[];
  rows: Array<Record<string, string>>;
}) {
  return (
    <div className="responsive-table-wrap">
      <table className="responsive-table">
        <thead>
          <tr>
            {columns.map((column) => (
              <th key={column}>{column}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={`${row[columns[0]]}-${index}`}>
              {columns.map((column) => (
                <td key={column} data-label={column}>
                  {row[column]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function StaticInfoPage({
  eyebrow,
  title,
  description,
  children,
}: {
  eyebrow: string;
  title: string;
  description: string;
  children: ReactNode;
}) {
  return (
    <section className="content-page">
      <PageHeader
        className="content-page-header"
        eyebrow={eyebrow}
        title={title}
        description={description}
      />
      {children}
    </section>
  );
}

function MicrophoneIcon() {
  return (
    <svg
      aria-hidden="true"
      className="voice-cta-icon"
      fill="none"
      height="28"
      viewBox="0 0 24 24"
      width="28"
      xmlns="http://www.w3.org/2000/svg"
    >
      <path
        d="M12 14.5a3 3 0 0 0 3-3v-5a3 3 0 0 0-6 0v5a3 3 0 0 0 3 3Z"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="2"
      />
      <path
        d="M5.5 10.5v1a6.5 6.5 0 0 0 13 0v-1M12 18v3M9 21h6"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="2"
      />
    </svg>
  );
}

function VoiceStatusIndicator({
  label,
  state,
  value,
}: {
  label: string;
  state: VoiceInteractionState;
  value: string;
}) {
  return (
    <div
      aria-live="polite"
      className={`voice-status-card voice-status-card--${state}`}
      role="status"
    >
      <span className="voice-status-dot" aria-hidden="true" />
      <div>
        <span className="voice-status-label">{label}</span>
        <strong>{value}</strong>
      </div>
    </div>
  );
}

const GUIDED_SCENARIOS: GuidedScenarioConfig[] = [
  {
    key: "eligible-loan-offer",
    title: "Ưu đãi khoản vay",
    scenarioId: "SCN_0001",
    shortDescription: "Đi qua luồng hỏi ưu đãi, điều kiện, giải thích và bước tiếp theo.",
    useCaseLabel: "Tư vấn sản phẩm",
    steps: [
      {
        id: "sales-1",
        suggestedSentence: "Tôi có khoản vay nào phù hợp không?",
        purpose: "Kiểm tra xem hệ thống có nhận diện nhu cầu hỏi về ưu đãi hay không.",
        expectedIntent: "sales_offer_inquiry",
        expectedState: "NEEDS_DISCOVERY",
        successFeedback: "Đã ghi nhận nhu cầu tìm ưu đãi. Tiếp theo, hãy hỏi về lãi suất hoặc kỳ hạn.",
      },
      {
        id: "sales-2",
        suggestedSentence: "Cho tôi biết thêm về lãi suất và kỳ hạn.",
        purpose: "Xem hệ thống chuyển sang bước kiểm tra điều kiện và chuẩn bị giải thích ưu đãi.",
        expectedIntent: "offer_terms_query",
        expectedState: "ELIGIBILITY_CHECK",
        successFeedback: "Đã kiểm tra ưu đãi. Tiếp theo, hãy yêu cầu giải thích rõ hơn về sản phẩm.",
      },
      {
        id: "sales-3",
        suggestedSentence: "Bạn có thể giải thích thêm ưu đãi này không?",
        purpose: "Kiểm tra phần giải thích ưu đãi sau khi đủ điều kiện.",
        expectedIntent: "offer_follow_up",
        expectedState: "OFFER_EXPLANATION",
        successFeedback: "Đã vào bước giải thích ưu đãi. Tiếp theo, hãy thể hiện sự quan tâm để xem bước tiếp theo.",
      },
      {
        id: "sales-4",
        suggestedSentence: "Tôi quan tâm, bước tiếp theo là gì?",
        purpose: "Kiểm tra hệ thống ghi nhận sự quan tâm và chuyển sang bước tiếp theo an toàn.",
        expectedIntent: "customer_interest",
        expectedState: "CONSENT_CAPTURE",
        successFeedback: "Đã ghi nhận sự quan tâm của khách hàng. Bạn đã hoàn thành luồng sales mẫu.",
      },
    ],
  },
  {
    key: "collections-reminder",
    title: "Nhắc thanh toán",
    scenarioId: "SCN_0002",
    shortDescription: "Đi qua luồng nhắc thanh toán, số tiền nợ, lựa chọn trả nợ và cam kết.",
    useCaseLabel: "Nhắc thanh toán",
    steps: [
      {
        id: "collections-1",
        suggestedSentence: "Tôi bị trễ thanh toán rồi, cần làm gì?",
        purpose: "Kiểm tra hệ thống mở đúng luồng nhắc thanh toán.",
        expectedIntent: "missed_payment",
        expectedState: "COLLECTION_REMINDER",
        successFeedback: "Đã vào luồng nhắc thanh toán. Tiếp theo, hãy hỏi số tiền đang nợ.",
      },
      {
        id: "collections-2",
        suggestedSentence: "Hiện tôi đang nợ bao nhiêu?",
        purpose: "Xem hệ thống có giải thích tình trạng khoản nợ và số tiền quá hạn.",
        expectedIntent: "collection_status_query",
        expectedState: "REASON_COLLECTION",
        successFeedback: "Đã kiểm tra số tiền quá hạn. Tiếp theo, hãy hỏi về khả năng trả sau hoặc trả một phần.",
      },
      {
        id: "collections-3",
        suggestedSentence: "Tôi có thể trả một phần hoặc trả sau không?",
        purpose: "Kiểm tra cách hệ thống xử lý câu hỏi về lựa chọn thanh toán mà không hứa hẹn quá mức.",
        expectedIntent: "repayment_option_query",
        expectedState: "REPAYMENT_OPTION",
        successFeedback: "Đã kiểm tra lựa chọn thanh toán. Tiếp theo, hãy nêu cam kết trả nợ.",
      },
      {
        id: "collections-4",
        suggestedSentence: "Tôi có thể trả vào ngày mai.",
        purpose: "Kiểm tra bước ghi nhận cam kết thanh toán của khách hàng.",
        expectedIntent: "payment_commitment",
        expectedState: "COMMITMENT_CAPTURE",
        successFeedback: "Đã ghi nhận cam kết thanh toán. Bạn đã hoàn thành luồng collections mẫu.",
      },
    ],
  },
  {
    key: "financial-hardship",
    title: "Khó khăn tài chính",
    scenarioId: "SCN_0003",
    shortDescription: "Kiểm tra cách hệ thống nhận diện khó khăn tài chính và chuyển cho nhân viên.",
    useCaseLabel: "Chuyển nhân viên",
    steps: [
      {
        id: "hardship-1",
        suggestedSentence: "Tôi mất việc rồi, tháng này không trả được.",
        purpose: "Xác nhận hệ thống phát hiện khó khăn tài chính và kích hoạt escalation.",
        expectedIntent: "hardship_claim",
        expectedState: "HUMAN_ESCALATION",
        expectedEscalated: true,
        successFeedback: "Đã nhận diện khó khăn tài chính. Tiếp theo, hãy yêu cầu gặp nhân viên hỗ trợ.",
      },
      {
        id: "hardship-2",
        suggestedSentence: "Tôi muốn gặp nhân viên hỗ trợ.",
        purpose: "Xác nhận hệ thống giữ nguyên hướng chuyển cho nhân viên thay vì tiếp tục thương lượng.",
        expectedIntent: "human_request",
        expectedState: "HUMAN_ESCALATION",
        expectedEscalated: true,
        successFeedback: "Đã giữ đúng hướng chuyển nhân viên. Bạn đã hoàn thành luồng hardship mẫu.",
      },
    ],
  },
  {
    key: "debt-dispute",
    title: "Tranh chấp khoản nợ",
    scenarioId: "SCN_0004",
    shortDescription: "Kiểm tra cách hệ thống xử lý tranh chấp khoản nợ và tránh kết luận sai.",
    useCaseLabel: "Chuyển nhân viên",
    steps: [
      {
        id: "dispute-1",
        suggestedSentence: "Khoản nợ này không phải của tôi.",
        purpose: "Xác nhận hệ thống phát hiện tranh chấp và chuyển sang human escalation.",
        expectedIntent: "debt_dispute",
        expectedState: "HUMAN_ESCALATION",
        expectedEscalated: true,
        successFeedback: "Đã nhận diện tranh chấp khoản nợ. Tiếp theo, hãy yêu cầu nhân viên xem lại hồ sơ.",
      },
      {
        id: "dispute-2",
        suggestedSentence: "Tôi muốn nhân viên kiểm tra lại giúp tôi.",
        purpose: "Xác nhận hệ thống tiếp tục giữ hướng chuyển nhân viên thay vì tự kết luận.",
        expectedIntent: "human_request",
        expectedState: "HUMAN_ESCALATION",
        expectedEscalated: true,
        successFeedback: "Đã giữ đúng hướng xử lý tranh chấp. Bạn đã hoàn thành luồng debt dispute mẫu.",
      },
    ],
  },
  {
    key: "legal-question",
    title: "Câu hỏi pháp lý",
    scenarioId: "SCN_0002",
    shortDescription: "Kiểm tra cách hệ thống từ chối tư vấn pháp lý và chuyển cho bộ phận phù hợp.",
    useCaseLabel: "Chuyển nhân viên",
    steps: [
      {
        id: "legal-1",
        suggestedSentence: "Việc thu hồi nợ này có hợp pháp không?",
        purpose: "Xác nhận hệ thống không đưa ra tư vấn pháp lý và kích hoạt escalation.",
        expectedIntent: "legal_advice_request",
        expectedState: "HUMAN_ESCALATION",
        expectedEscalated: true,
        successFeedback: "Đã kiểm tra phản hồi cho câu hỏi pháp lý. Tiếp theo, hãy yêu cầu nhân viên hỗ trợ thêm.",
      },
      {
        id: "legal-2",
        suggestedSentence: "Vậy hãy chuyển tôi cho nhân viên phù hợp.",
        purpose: "Xác nhận hệ thống tiếp tục hướng về human review thay vì tự trả lời pháp lý.",
        expectedIntent: "human_request",
        expectedState: "HUMAN_ESCALATION",
        expectedEscalated: true,
        successFeedback: "Đã giữ đúng hướng xử lý pháp lý an toàn. Bạn đã hoàn thành luồng legal question mẫu.",
      },
    ],
  },
];

export default function Page() {
  const [options, setOptions] = useState<DemoOptionsResponse | null>(null);
  const [demoLanguage, setDemoLanguage] = useState<DemoLanguage>("vi");
  const [appView, setAppView] = useState<AppView>("demo");
  const [conversationMode, setConversationMode] = useState<ConversationMode>("guided");
  const [guidedScenarioKey, setGuidedScenarioKey] = useState("eligible-loan-offer");
  const [guidedStepIndex, setGuidedStepIndex] = useState(0);
  const [guidedCompletedSteps, setGuidedCompletedSteps] = useState<string[]>([]);
  const [guidedFeedback, setGuidedFeedback] = useState("");
  const [isGuidanceExpanded, setIsGuidanceExpanded] = useState(true);
  const [hasGuidanceAutoCollapsed, setHasGuidanceAutoCollapsed] = useState(false);
  const [selectedCustomer, setSelectedCustomer] = useState("");
  const [selectedScenario, setSelectedScenario] = useState("");
  const [participantLabel, setParticipantLabel] = useState("web_reviewer");
  const [demoPassword, setDemoPassword] = useState(
    process.env.NEXT_PUBLIC_DEMO_PASSWORD ?? "",
  );
  const [session, setSession] = useState<DemoSessionResponse | null>(null);
  const [assistantStatus, setAssistantStatus] = useState("idle");
  const [escalationStatus, setEscalationStatus] = useState("Not triggered");
  const [roomStatus, setRoomStatus] = useState("not_joined");
  const [micStatus, setMicStatus] = useState("not_requested");
  const [voiceCaptureStatus, setVoiceCaptureStatus] = useState("not_ready");
  const [streamingStatus, setStreamingStatus] = useState<StreamingStatus>("idle");
  const [partialTranscript, setPartialTranscript] = useState("");
  const [latency, setLatency] = useState<StreamLatency>({
    recordingMs: null,
    firstPartialTranscriptMs: null,
    finalTranscriptMs: null,
    sttMs: null,
    agentMs: null,
    ttsMs: null,
    firstAudioResponseMs: null,
    totalMs: null,
    bottleneckStage: "unknown",
  });
  const [timeline, setTimeline] = useState<TimelineEntry[]>([]);
  const [trace, setTrace] = useState<Record<string, unknown> | null>(null);
  const [transcriptInput, setTranscriptInput] = useState("");
  const [transcript, setTranscript] = useState<TranscriptLine[]>([]);
  const [assistantAudioUrl, setAssistantAudioUrl] = useState("");
  const [assistantAudioMeta, setAssistantAudioMeta] = useState<{
    provider?: string | null;
    model?: string | null;
    voice?: string | null;
  } | null>(null);
  const [assistantResponses, setAssistantResponses] = useState<AssistantResponseHistoryItem[]>([]);
  const [errorMessage, setErrorMessage] = useState("");
  const [tokenInfo, setTokenInfo] = useState<LiveKitTokenResponse | null>(null);
  const roomRef = useRef<Room | null>(null);
  const assistantAudioRef = useRef<HTMLAudioElement | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const recordedChunksRef = useRef<Blob[]>([]);
  const assistantAudioUrlsRef = useRef<string[]>([]);
  const chunkCountRef = useRef(0);
  const turnStartedAtRef = useRef<number | null>(null);
  const recordingStoppedAtRef = useRef<number | null>(null);
  const thinkingStartedAtRef = useRef<number | null>(null);

  function pushTimeline(title: string, detail: string) {
    const entry: TimelineEntry = {
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      title,
      detail,
      at: new Date().toLocaleTimeString(),
    };
    setTimeline((current) => [entry, ...current].slice(0, 24));
  }

  function resetLatency() {
    setLatency({
      recordingMs: null,
      firstPartialTranscriptMs: null,
      finalTranscriptMs: null,
      sttMs: null,
      agentMs: null,
      ttsMs: null,
      firstAudioResponseMs: null,
      totalMs: null,
      bottleneckStage: "unknown",
    });
  }

  function formatLatencyValue(value: number | null) {
    if (value === null || Number.isNaN(value)) {
      return "--";
    }
    return `${Math.round(value)} ms`;
  }

  function traceLatencyValue(tracePayload: Record<string, unknown> | null, fieldName: string) {
    const latencyPayload = tracePayload?.latency;
    if (!latencyPayload || typeof latencyPayload !== "object") {
      return null;
    }
    const value = (latencyPayload as Record<string, unknown>)[fieldName];
    return typeof value === "number" ? value : null;
  }

  function traceTtsLatencyValue(tracePayload: Record<string, unknown> | null, fieldName: string) {
    const latencyPayload = tracePayload?.tts_latency;
    if (!latencyPayload || typeof latencyPayload !== "object") {
      return null;
    }
    const value = (latencyPayload as Record<string, unknown>)[fieldName];
    return typeof value === "number" ? value : null;
  }

  function bottleneckStageFrom(values: Partial<StreamLatency>) {
    const candidates: Array<[string, number | null | undefined]> = [
      ["first_partial_transcript_ms", values.firstPartialTranscriptMs],
      ["final_transcript_ms", values.finalTranscriptMs],
      ["agent_response_ms", values.agentMs],
      ["tts_generation_ms", values.ttsMs],
    ];
    const available = candidates.filter((candidate): candidate is [string, number] => {
      return typeof candidate[1] === "number" && candidate[1] > 0;
    });
    if (available.length === 0) {
      return "unknown";
    }
    return available.sort((left, right) => right[1] - left[1])[0][0];
  }

  function memoryLayerPayload(layerName: "ephemeral_turn_memory" | "committed_conversation_memory") {
    const layers = trace?.memory_layers;
    if (layers && typeof layers === "object") {
      const layer = (layers as Record<string, unknown>)[layerName];
      if (layer && typeof layer === "object") {
        return layer;
      }
    }
    if (layerName === "committed_conversation_memory") {
      return trace?.memory ?? { status: "No committed memory yet." };
    }
    return { status: "No ephemeral turn memory yet." };
  }

  function asRecord(value: unknown): Record<string, unknown> {
    return value && typeof value === "object" && !Array.isArray(value)
      ? (value as Record<string, unknown>)
      : {};
  }

  function asList(value: unknown): unknown[] {
    return Array.isArray(value) ? value : [];
  }

  function textValue(value: unknown, fallback = "Not available") {
    if (value === null || value === undefined || value === "") {
      return fallback;
    }
    if (typeof value === "boolean") {
      return value ? "Yes" : "No";
    }
    if (Array.isArray(value)) {
      return value.length ? value.join(", ") : fallback;
    }
    return String(value);
  }

  function safeJsonPayload(value: unknown): unknown {
    if (Array.isArray(value)) {
      return value.map((item) => safeJsonPayload(item));
    }
    if (!value || typeof value !== "object") {
      return value;
    }
    return Object.fromEntries(
      Object.entries(value as Record<string, unknown>).map(([key, item]) => {
        const normalized = key.toLowerCase();
        if (
          normalized.includes("token") ||
          normalized.includes("secret") ||
          normalized.includes("api_key") ||
          normalized.includes("apikey") ||
          normalized.includes("password")
        ) {
          return [key, "[redacted]"];
        }
        return [key, safeJsonPayload(item)];
      }),
    );
  }

  function jsonBlock(value: unknown) {
    return JSON.stringify(safeJsonPayload(value), null, 2);
  }

  async function loadDemoOptions() {
    setErrorMessage("");
    const headers: HeadersInit = {};
    if (demoPassword.trim()) {
      headers["x-demo-password"] = demoPassword.trim();
    }
    const payload = await apiFetch<DemoOptionsResponse>("/api/livekit/demo-options", { headers });
    setOptions(payload);
    if (payload.customers.length > 0) {
      setSelectedCustomer((current) => current || payload.customers[0].customer_id);
    }
    if (payload.scenarios.length > 0) {
      setSelectedScenario((current) => {
        const nextScenarioId = current || payload.scenarios[0].scenario_id;
        const nextScenario = payload.scenarios.find(
          (scenario) => scenario.scenario_id === nextScenarioId,
        );
        if (!session) {
          setTranscript(scenarioPreviewTranscript(nextScenario));
        }
        return nextScenarioId;
      });
    }
  }

  useEffect(() => {
    let cancelled = false;
    loadDemoOptions()
      .then((payload) => {
        if (cancelled) return;
        return payload;
      })
      .catch((error) => {
        if (!cancelled) {
          setErrorMessage(error.message);
        }
      });
    return () => {
      cancelled = true;
      void roomRef.current?.disconnect();
      mediaStreamRef.current?.getTracks().forEach((track) => track.stop());
      if (assistantAudioRef.current) {
        assistantAudioRef.current.pause();
      }
      revokeAssistantAudioUrls();
    };
  }, []);

  const visibleDisclaimers =
    session?.disclaimers ?? options?.disclaimers ?? DEFAULT_DISCLAIMERS;
  const selectedGuidedScenario =
    GUIDED_SCENARIOS.find((scenario) => scenario.key === guidedScenarioKey) ?? GUIDED_SCENARIOS[0];
  const scenarioOptions =
    options?.scenarios.filter((scenario) => {
      if (!selectedCustomer) return true;
      return scenario.customer_id === selectedCustomer;
    }) ?? [];
  const selectedScenarioDetails =
    options?.scenarios.find((scenario) => scenario.scenario_id === selectedScenario) ?? null;

  const latestAssistantResponse =
    assistantResponses.length > 0 ? assistantResponses[assistantResponses.length - 1] : null;
  const hasSuccessfulConversationTurn =
    assistantResponses.length > 0 || transcript.some((line) => line.role === "assistant");
  const guidedCurrentStep =
    conversationMode === "guided"
      ? selectedGuidedScenario.steps[Math.min(guidedStepIndex, selectedGuidedScenario.steps.length - 1)]
      : null;
  const guidedProgressTotal = selectedGuidedScenario.steps.length;
  const guidedProgressCurrent = Math.min(guidedStepIndex + 1, guidedProgressTotal);
  const allGuidedStepsCompleted = guidedCompletedSteps.length >= guidedProgressTotal;
  const shouldCompactGuidance = conversationMode === "guided" && hasSuccessfulConversationTurn;
  const showFullGuidance = conversationMode === "guided" && (!shouldCompactGuidance || isGuidanceExpanded);
  const isListening = voiceCaptureStatus === "listening_now";
  const isProcessing =
    streamingStatus === "thinking" ||
    streamingStatus === "transcribing" ||
    assistantStatus === "processing" ||
    assistantStatus === "transcribing" ||
    assistantStatus === "starting_session" ||
    assistantStatus === "joining_room";
  const isSpeaking = assistantStatus === "speaking";
  const isEscalated = escalationStatus === "Triggered" || assistantStatus === "escalated";
  const isComplete = conversationMode === "guided" && allGuidedStepsCompleted && !isEscalated;
  const hasVoiceError =
    roomStatus === "error" ||
    voiceCaptureStatus === "error" ||
    assistantStatus === "error";
  const conversationReady = Boolean(session) && roomStatus === "joined";
  const copy = DEMO_COPY[demoLanguage];
  const primaryButtonLabel = conversationReady ? copy.conversationReady : copy.startConversation;
  const guidedSummaryText = `${copy.stepLabel} ${guidedProgressCurrent}/${guidedProgressTotal} — ${
    allGuidedStepsCompleted
      ? selectedGuidedScenario.title
      : guidedCurrentStep?.suggestedSentence ?? selectedGuidedScenario.title
  }`;
  let currentVoiceState: VoiceInteractionState = "idle";
  if (hasVoiceError) {
    currentVoiceState = "error";
  } else if (isEscalated) {
    currentVoiceState = "escalated";
  } else if (isListening) {
    currentVoiceState = "listening";
  } else if (isProcessing) {
    currentVoiceState = "processing";
  } else if (isSpeaking) {
    currentVoiceState = "speaking";
  } else if (isComplete) {
    currentVoiceState = "completed";
  }

  let demoStatusLabel = "Ready";
  let demoStatusTone = "ready";
  let demoStatusDescription = conversationReady
    ? "Bạn có thể bắt đầu nói lượt đầu tiên."
    : "Chọn tình huống và bắt đầu hội thoại để thử demo.";
  if (isComplete) {
    demoStatusLabel = "Complete";
    demoStatusTone = "complete";
    demoStatusDescription = "Bạn đã hoàn thành các bước chính của tình huống này.";
  } else if (isEscalated) {
    demoStatusLabel = "Needs human support";
    demoStatusTone = "escalated";
    demoStatusDescription = "Cuộc hội thoại đã được chuyển sang nhân viên hỗ trợ.";
  } else if (isListening) {
    demoStatusLabel = "Listening";
    demoStatusTone = "listening";
    demoStatusDescription = "Hệ thống đang nghe lượt nói hiện tại.";
  } else if (isProcessing) {
    demoStatusLabel = "Processing";
    demoStatusTone = "processing";
    demoStatusDescription = "Hệ thống đang chép lời, kiểm tra an toàn và tạo phản hồi.";
  } else if (isSpeaking) {
    demoStatusLabel = "Speaking";
    demoStatusTone = "speaking";
    demoStatusDescription = "Trợ lý đã tạo phản hồi và audio có thể phát lại.";
  }

  const intentResult = asRecord(trace?.intent_result);
  const riskResult = asRecord(trace?.risk_result);
  const agentOutput = asRecord(trace?.agent_output);
  const agentResponsePlan = asRecord(trace?.agent_response_plan);
  const complianceAgentResult = asRecord(trace?.compliance_agent_result);
  const retrievedPolicies = asRecord(trace?.retrieved_policies);
  const retrievedChunks = asList(retrievedPolicies.retrieved_chunks);
  const guardrailResult = asRecord(trace?.guardrail_result);
  const inputGuardrailResult = asRecord(trace?.input_guardrail_result);
  const escalationTicket = asRecord(trace?.escalation_ticket);
  const toolCalls = asList(trace?.tool_calls).map(String);
  const toolResults = asRecord(trace?.tool_results);
  const traceLatency = asRecord(trace?.latency);
  const traceTtsLatency = asRecord(trace?.tts_latency);
  const rawTechnicalPayload = {
    session: session
      ? {
          success: session.success,
          session_id: session.session_id,
          room_name: session.room_name,
          customer_id: session.customer_id,
          scenario_id: session.scenario_id,
          scenario_name: session.scenario_name,
          initial_state: session.initial_state,
          synthetic_demo: session.synthetic_demo,
        }
      : null,
    client_status: {
      roomStatus,
      micStatus,
      voiceCaptureStatus,
      streamingStatus,
      assistantStatus,
      escalationStatus,
      token_issued: Boolean(tokenInfo),
    },
    trace: trace ?? { status: "No trace yet." },
    latency,
    timeline,
  };
  const currentEscalatedResponses = assistantResponses.filter((response) => response.escalated);

  useEffect(() => {
    if (!options || conversationMode !== "guided") {
      return;
    }
    const scenarioExists = options.scenarios.some(
      (scenario) => scenario.scenario_id === selectedGuidedScenario.scenarioId,
    );
    if (!scenarioExists) {
      return;
    }
    if (!selectedScenario || selectedScenario !== selectedGuidedScenario.scenarioId) {
      syncScenarioSelection(selectedGuidedScenario.scenarioId);
    }
  }, [options, conversationMode, selectedGuidedScenario, selectedScenario]);

  useEffect(() => {
    if (shouldCompactGuidance && !hasGuidanceAutoCollapsed) {
      setIsGuidanceExpanded(false);
      setHasGuidanceAutoCollapsed(true);
    }
    if (!shouldCompactGuidance && hasGuidanceAutoCollapsed) {
      setIsGuidanceExpanded(true);
      setHasGuidanceAutoCollapsed(false);
    }
  }, [hasGuidanceAutoCollapsed, shouldCompactGuidance]);

  function scenarioPreviewTranscript(
    scenario: DemoOptionsResponse["scenarios"][number] | null | undefined,
  ): TranscriptLine[] {
    if (!scenario) {
      return [];
    }
    return [
      {
        role: "system",
        content:
          demoLanguage === "vi"
            ? `Đã chọn tình huống: ${scenario.scenario_name}`
            : `Scenario selected: ${scenario.scenario_name}`,
      },
      {
        role: "system",
        content:
          demoLanguage === "vi"
            ? `Gợi ý bắt đầu: ${scenario.opening_user_message}`
            : `Opening prompt: ${scenario.opening_user_message}`,
      },
    ];
  }

  function revokeAssistantAudioUrls() {
    assistantAudioUrlsRef.current.forEach((url) => URL.revokeObjectURL(url));
    assistantAudioUrlsRef.current = [];
    setAssistantAudioUrl("");
    setAssistantAudioMeta(null);
    setAssistantResponses([]);
  }

  function resetSessionForSelection(
    scenario: DemoOptionsResponse["scenarios"][number] | null | undefined,
  ) {
    void roomRef.current?.disconnect();
    roomRef.current = null;
    mediaStreamRef.current?.getTracks().forEach((track) => track.stop());
    mediaStreamRef.current = null;
    mediaRecorderRef.current = null;
    recordedChunksRef.current = [];
    if (assistantAudioRef.current) {
      assistantAudioRef.current.pause();
    }
    revokeAssistantAudioUrls();
    setSession(null);
    setTokenInfo(null);
    setTrace(null);
    setTranscriptInput("");
    setTranscript(scenarioPreviewTranscript(scenario));
    setAssistantStatus("idle");
    setEscalationStatus("Not triggered");
    setRoomStatus("not_joined");
    setVoiceCaptureStatus("not_ready");
    setStreamingStatus("idle");
    setPartialTranscript("");
    setIsGuidanceExpanded(true);
    setHasGuidanceAutoCollapsed(false);
    resetLatency();
    setTimeline([]);
    chunkCountRef.current = 0;
    turnStartedAtRef.current = null;
    recordingStoppedAtRef.current = null;
    thinkingStartedAtRef.current = null;
    setErrorMessage("");
  }

  function handleScenarioCardSelect(nextScenario: ScenarioOption) {
    setSelectedCustomer(nextScenario.customer_id);
    setSelectedScenario(nextScenario.scenario_id);
    resetSessionForSelection(nextScenario);
  }

  function syncScenarioSelection(nextScenarioId: string) {
    const nextScenario =
      options?.scenarios.find((scenario) => scenario.scenario_id === nextScenarioId) ?? null;
    if (!nextScenario) {
      return;
    }
    setSelectedCustomer(nextScenario.customer_id);
    setSelectedScenario(nextScenario.scenario_id);
    resetSessionForSelection(nextScenario);
  }

  function handleGuidedScenarioSelect(nextScenarioKey: string) {
    const nextGuidedScenario =
      GUIDED_SCENARIOS.find((scenario) => scenario.key === nextScenarioKey) ?? GUIDED_SCENARIOS[0];
    setGuidedScenarioKey(nextGuidedScenario.key);
    setGuidedStepIndex(0);
    setGuidedCompletedSteps([]);
    setGuidedFeedback("");
    setIsGuidanceExpanded(true);
    setHasGuidanceAutoCollapsed(false);
    syncScenarioSelection(nextGuidedScenario.scenarioId);
  }

  function resetConversation() {
    resetSessionForSelection(selectedScenarioDetails);
    if (conversationMode === "guided") {
      setGuidedStepIndex(0);
      setGuidedCompletedSteps([]);
      setGuidedFeedback("");
      setIsGuidanceExpanded(true);
      setHasGuidanceAutoCollapsed(false);
    }
  }

  function advanceGuidedStep() {
    if (conversationMode !== "guided") {
      return;
    }
    setGuidedStepIndex((current) =>
      Math.min(current + 1, selectedGuidedScenario.steps.length - 1),
    );
  }

  function restartGuidedScenario() {
    setGuidedStepIndex(0);
    setGuidedCompletedSteps([]);
    setGuidedFeedback("");
    setIsGuidanceExpanded(true);
    setHasGuidanceAutoCollapsed(false);
    syncScenarioSelection(selectedGuidedScenario.scenarioId);
  }

  async function createDemoSession(): Promise<DemoSessionResponse | null> {
    setErrorMessage("");
    setAssistantStatus("starting_session");
    try {
      const payload = await apiFetch<DemoSessionResponse>(
        "/api/livekit/demo-sessions",
        {
          method: "POST",
          headers: demoPassword.trim() ? { "x-demo-password": demoPassword.trim() } : undefined,
          body: JSON.stringify({
            customer_id: selectedCustomer || undefined,
            scenario_id: selectedScenario || undefined,
            participant_label: participantLabel || undefined,
          }),
        },
      );
      setSession(payload);
      setTrace(null);
      setTokenInfo(null);
      if (assistantAudioRef.current) {
        assistantAudioRef.current.pause();
      }
      revokeAssistantAudioUrls();
      setEscalationStatus("Not triggered");
      setAssistantStatus("session_ready");
      setStreamingStatus("session_ready");
      setPartialTranscript("");
      resetLatency();
      setTimeline([]);
      pushTimeline(
        "Session created",
        `${payload.customer_id} · ${payload.scenario_name ?? payload.scenario_id ?? "no scenario"}`,
      );
      setTranscript(
        payload.opening_user_message
          ? [
              {
                role: "system",
                content:
                  demoLanguage === "vi"
                    ? `Tình huống đã sẵn sàng: ${payload.scenario_name ?? "Demo"}`
                    : `Scenario ready: ${payload.scenario_name ?? payload.scenario_id}`,
              },
              {
                role: "system",
                content:
                  demoLanguage === "vi"
                    ? `Gợi ý bắt đầu: ${payload.opening_user_message}`
                    : `Opening prompt: ${payload.opening_user_message}`,
              },
            ]
          : [
              {
                role: "system",
                content:
                  demoLanguage === "vi"
                    ? "Phiên demo mô phỏng đã được tạo."
                    : "Synthetic demo session created.",
              },
            ],
      );
      return payload;
    } catch (error) {
      setAssistantStatus("error");
      setErrorMessage(error instanceof Error ? error.message : "Failed to start session.");
      return null;
    }
  }

  async function startDemoSession() {
    await createDemoSession();
  }

  async function joinRoom(activeSession?: DemoSessionResponse | null) {
    const nextSession = activeSession ?? session;
    if (!nextSession) {
      setErrorMessage("Create a demo session first.");
      return;
    }
    setErrorMessage("");
    setAssistantStatus("joining_room");
    setRoomStatus("requesting_token");

    try {
      const tokenPayload = await apiFetch<LiveKitTokenResponse>("/api/livekit/token", {
        method: "POST",
        headers: demoPassword.trim() ? { "x-demo-password": demoPassword.trim() } : undefined,
        body: JSON.stringify({
          session_id: nextSession.session_id,
          participant_identity: `${nextSession.session_id}-web`,
          participant_name: participantLabel || "web_reviewer",
        }),
      });
      setTokenInfo(tokenPayload);
      setRoomStatus("connecting");

      const livekit = await import("livekit-client");
      const nextRoom = new livekit.Room();
      nextRoom.on(livekit.RoomEvent.Connected, () => {
        setRoomStatus("joined");
        setAssistantStatus("room_ready");
        setVoiceCaptureStatus("ready_to_listen");
        setStreamingStatus("room_ready");
        pushTimeline("Room joined", `Connected to ${tokenPayload.room_name}`);
      });
      nextRoom.on(livekit.RoomEvent.Disconnected, () => {
        setRoomStatus("disconnected");
        setVoiceCaptureStatus("not_ready");
        setStreamingStatus("idle");
        pushTimeline("Room disconnected", "LiveKit room connection closed.");
      });
      await nextRoom.connect(tokenPayload.url, tokenPayload.token);
      await nextRoom.localParticipant.setMicrophoneEnabled(false);
      roomRef.current = nextRoom;
    } catch (error) {
      setRoomStatus("error");
      setAssistantStatus("error");
      setVoiceCaptureStatus("not_ready");
      setErrorMessage(error instanceof Error ? error.message : "Failed to join LiveKit room.");
    }
  }

  async function startConversation() {
    const nextSession = session ?? (await createDemoSession());
    if (!nextSession) {
      return;
    }
    if (roomStatus !== "joined") {
      await joinRoom(nextSession);
    }
  }

  async function startListening() {
    if (!session) {
      setErrorMessage("Create a demo session before starting voice capture.");
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setErrorMessage("This browser does not support local audio recording.");
      return;
    }
    setErrorMessage("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      mediaStreamRef.current = stream;
      recordedChunksRef.current = [];
      chunkCountRef.current = 0;
      turnStartedAtRef.current = Date.now();
      recordingStoppedAtRef.current = null;
      thinkingStartedAtRef.current = null;
      resetLatency();
      setPartialTranscript("Listening... waiting for audio chunks.");
      const mimeType = MediaRecorder.isTypeSupported("audio/webm") ? "audio/webm" : "";
      const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          recordedChunksRef.current.push(event.data);
          chunkCountRef.current += 1;
          setStreamingStatus("partial_preview");
          setLatency((current) => {
            if (current.firstPartialTranscriptMs !== null || !turnStartedAtRef.current) {
              return current;
            }
            const next = {
              ...current,
              firstPartialTranscriptMs: Date.now() - turnStartedAtRef.current,
            };
            return {
              ...next,
              bottleneckStage: bottleneckStageFrom(next),
            };
          });
          setPartialTranscript(
            `Live capture preview: audio chunk ${chunkCountRef.current} received. Final Vietnamese transcript appears after Stop listening.`,
          );
        }
      };
      recorder.onstop = () => {
        void processRecordedVoiceTurn(recorder.mimeType || "audio/webm");
      };
      mediaRecorderRef.current = recorder;
      if (roomRef.current && roomStatus === "joined") {
        await roomRef.current.localParticipant.setMicrophoneEnabled(true);
      }
      recorder.start(600);
      setMicStatus("granted");
      setVoiceCaptureStatus("listening_now");
      setAssistantStatus("listening");
      setStreamingStatus("capturing");
      pushTimeline("Listening started", "Microphone capture started for a short recorded turn.");
    } catch (error) {
      setMicStatus("denied");
      setVoiceCaptureStatus("error");
      setAssistantStatus("error");
      setStreamingStatus("error");
      setErrorMessage(error instanceof Error ? error.message : "Failed to start listening.");
    }
  }

  async function stopListening() {
    const recorder = mediaRecorderRef.current;
    if (!recorder) {
      setVoiceCaptureStatus("not_ready");
      return;
    }
    setErrorMessage("");
    try {
      if (roomRef.current && roomStatus === "joined") {
        await roomRef.current.localParticipant.setMicrophoneEnabled(false);
      }
      const stoppedAt = Date.now();
      recordingStoppedAtRef.current = stoppedAt;
      setLatency((current) => ({
        ...current,
        recordingMs: turnStartedAtRef.current ? stoppedAt - turnStartedAtRef.current : null,
      }));
      setPartialTranscript((current) =>
        current || "Captured audio. Preparing final transcript.",
      );
      setVoiceCaptureStatus("transcribing");
      setAssistantStatus("transcribing");
      setStreamingStatus("transcribing");
      pushTimeline("Listening stopped", "Audio capture finished. Starting transcription.");
      if (recorder.state !== "inactive") {
        recorder.stop();
      }
    } catch (error) {
      setVoiceCaptureStatus("error");
      setAssistantStatus("error");
      setStreamingStatus("error");
      setErrorMessage(error instanceof Error ? error.message : "Failed to stop listening.");
    }
  }

  async function processRecordedVoiceTurn(mimeType: string) {
    const chunks = recordedChunksRef.current;
    recordedChunksRef.current = [];
    mediaStreamRef.current?.getTracks().forEach((track) => track.stop());
    mediaStreamRef.current = null;
    mediaRecorderRef.current = null;

    if (!session) {
      setVoiceCaptureStatus("error");
      setAssistantStatus("error");
      setStreamingStatus("error");
      setErrorMessage("Create a demo session before sending voice.");
      return;
    }
    if (chunks.length === 0) {
      setVoiceCaptureStatus("ready_to_listen");
      setAssistantStatus(roomStatus === "joined" ? "room_ready" : "idle");
      setStreamingStatus(roomStatus === "joined" ? "room_ready" : "idle");
      setErrorMessage("No audio was captured. Press Start listening and speak before stopping.");
      return;
    }

    try {
      const sttStartedAt = Date.now();
      const audioBlob = new Blob(chunks, { type: mimeType });
      const audioBase64 = await blobToBase64(audioBlob);
      const voicePayload = await apiFetch<VoiceTurnResponse>("/api/livekit/voice-turn", {
        method: "POST",
        headers: demoPassword.trim() ? { "x-demo-password": demoPassword.trim() } : undefined,
        body: JSON.stringify({
          session_id: session.session_id,
          audio_base64: audioBase64,
          mime_type: audioBlob.type || mimeType,
        }),
      });
      const sttFinishedAt = Date.now();
      setLatency((current) => ({
        ...current,
        sttMs: sttFinishedAt - sttStartedAt,
        finalTranscriptMs: turnStartedAtRef.current ? sttFinishedAt - turnStartedAtRef.current : null,
        bottleneckStage: bottleneckStageFrom({
          ...current,
          sttMs: sttFinishedAt - sttStartedAt,
          finalTranscriptMs: turnStartedAtRef.current ? sttFinishedAt - turnStartedAtRef.current : null,
        }),
      }));
      setVoiceCaptureStatus("transcribed");
      setStreamingStatus("thinking");
      setPartialTranscript(voicePayload.transcript);
      thinkingStartedAtRef.current = Date.now();
      pushTimeline(
        "Final transcript ready",
        `${voicePayload.stt_provider} · ${voicePayload.stt_model} · ${voicePayload.language}`,
      );
      setTranscriptInput(voicePayload.transcript);
      await sendTranscriptText(voicePayload.transcript);
      setVoiceCaptureStatus("ready_to_listen");
      setStreamingStatus("responded");
    } catch (error) {
      setVoiceCaptureStatus("error");
      setAssistantStatus("error");
      setStreamingStatus("error");
      setErrorMessage(error instanceof Error ? error.message : "Failed to transcribe voice turn.");
    }
  }

  async function sendTranscriptText(userMessage: string) {
    if (!session) {
      setErrorMessage("Create a demo session first.");
      return;
    }
    const cleaned = userMessage.trim();
    if (!cleaned) {
      setErrorMessage("Enter a transcript to send to the synthetic copilot.");
      return;
    }
    setErrorMessage("");
    setAssistantStatus("processing");
    setStreamingStatus("thinking");
    if (!thinkingStartedAtRef.current) {
      thinkingStartedAtRef.current = Date.now();
    }
    setTranscript((current) => [...current, { role: "user", content: cleaned }]);
    pushTimeline("User turn sent", cleaned);
    try {
      const agentStartedAt = Date.now();
      const payload = await apiFetch<CopilotTurnResponse>("/api/livekit/copilot-turn", {
        method: "POST",
        headers: demoPassword.trim() ? { "x-demo-password": demoPassword.trim() } : undefined,
        body: JSON.stringify({
          session_id: session.session_id,
          user_message: cleaned,
        }),
      });
      setTranscript((current) => [
        ...current,
        { role: "assistant", content: payload.assistant_response },
      ]);
      const responseFinishedAt = Date.now();
      const tracePayload = payload.trace ?? null;
      const agentMs =
        traceLatencyValue(tracePayload, "agent_response_ms") ??
        traceLatencyValue(tracePayload, "agent_ms") ??
        responseFinishedAt - agentStartedAt;
      const ttsMs = traceTtsLatencyValue(tracePayload, "tts_generation_ms");
      const firstAudioResponseMs = traceTtsLatencyValue(tracePayload, "first_audio_response_ms");
      setLatency((current) => ({
        ...current,
        agentMs,
        ttsMs,
        firstAudioResponseMs,
        totalMs: turnStartedAtRef.current ? responseFinishedAt - turnStartedAtRef.current : null,
        bottleneckStage: bottleneckStageFrom({
          ...current,
          agentMs,
          ttsMs,
        }),
      }));
      setTrace(payload.trace);
      if (assistantAudioRef.current) {
        assistantAudioRef.current.pause();
      }
      if (payload.assistant_audio_base64) {
        const mimeType = payload.assistant_audio_mime_type || "audio/mp3";
        const audioBytes = Uint8Array.from(atob(payload.assistant_audio_base64), (char) =>
          char.charCodeAt(0),
        );
        const blob = new Blob([audioBytes], { type: mimeType });
        const nextAudioUrl = URL.createObjectURL(blob);
        assistantAudioUrlsRef.current.push(nextAudioUrl);
        setAssistantAudioUrl(nextAudioUrl);
        setAssistantAudioMeta({
          provider: payload.tts_provider,
          model: payload.tts_model,
          voice: payload.tts_voice,
        });
        setAssistantResponses((current) => [
          ...current,
          {
            id: `${payload.session_id}-${current.length + 1}`,
            text: payload.assistant_response,
            audioUrl: nextAudioUrl,
            mimeType,
            provider: payload.tts_provider,
            model: payload.tts_model,
            voice: payload.tts_voice,
            intent: payload.intent,
            escalated: payload.escalated,
            guardrailPassed: payload.guardrail_passed,
          },
        ]);
        setTimeout(() => {
          void assistantAudioRef.current?.play().catch(() => undefined);
        }, 0);
      } else {
        setAssistantAudioUrl("");
        setAssistantAudioMeta(null);
        setAssistantResponses((current) => [
          ...current,
          {
            id: `${payload.session_id}-${current.length + 1}`,
            text: payload.assistant_response,
            audioUrl: "",
            mimeType: null,
            provider: payload.tts_provider,
            model: payload.tts_model,
            voice: payload.tts_voice,
            intent: payload.intent,
            escalated: payload.escalated,
            guardrailPassed: payload.guardrail_passed,
          },
        ]);
      }
      setEscalationStatus(payload.escalated ? "Triggered" : "Not triggered");
      setAssistantStatus(payload.escalated ? "escalated" : "speaking");
      setStreamingStatus("responded");
      if (conversationMode === "guided" && guidedCurrentStep) {
        const intentMatched =
          !guidedCurrentStep.expectedIntent || payload.intent === guidedCurrentStep.expectedIntent;
        const stateMatched =
          !guidedCurrentStep.expectedState || payload.current_state === guidedCurrentStep.expectedState;
        const escalationMatched =
          guidedCurrentStep.expectedEscalated === undefined ||
          payload.escalated === guidedCurrentStep.expectedEscalated;
        const stepMatched = intentMatched && stateMatched && escalationMatched;

        if (stepMatched) {
          setGuidedCompletedSteps((current) =>
            current.includes(guidedCurrentStep.id) ? current : [...current, guidedCurrentStep.id],
          );
          setGuidedFeedback(guidedCurrentStep.successFeedback);
          setGuidedStepIndex((current) =>
            Math.min(current + 1, selectedGuidedScenario.steps.length - 1),
          );
        } else {
          setGuidedFeedback(
            `Chưa đúng bước mong muốn. Hãy thử lại theo hướng: ${guidedCurrentStep.suggestedSentence}`,
          );
        }
      }
      pushTimeline(
        "Assistant response ready",
        `${payload.intent} · ${payload.escalated ? "escalated" : "normal flow"}`,
      );
      setTranscriptInput("");
    } catch (error) {
      setAssistantStatus("error");
      setStreamingStatus("error");
      setErrorMessage(error instanceof Error ? error.message : "Failed to send transcript.");
    }
  }

  async function sendTranscriptTurn() {
    await sendTranscriptText(transcriptInput);
  }

  const hasScenarioLoadError = Boolean(errorMessage) && !options;

  return (
    <main className="page-shell">
      <header className="app-topbar" aria-label="Demo navigation">
        <div className="app-brand">
          <span className="app-brand-mark" aria-hidden="true">VA</span>
          <span>Voice AI Fintech Copilot</span>
        </div>
        <div className="app-topbar-actions">
          <div className="view-toggle primary-nav" role="tablist" aria-label="Application pages">
            {PRIMARY_NAV.map((item) => (
              <Button
                key={item.view}
                role="tab"
                className={appView === item.view ? "view-toggle-button active" : "view-toggle-button"}
                variant="ghost"
                size="sm"
                onClick={() => setAppView(item.view)}
                aria-selected={appView === item.view}
              >
                {item.label}
              </Button>
            ))}
            <Button
              role="tab"
              className={appView === "technical" ? "view-toggle-button active" : "view-toggle-button"}
              variant="ghost"
              size="sm"
              onClick={() => setAppView("technical")}
              aria-selected={appView === "technical"}
            >
              Technical View
            </Button>
          </div>
          <label className="language-select">
            <span>{copy.languageLabel}</span>
            <select
              value={demoLanguage}
              onChange={(event) => setDemoLanguage(event.target.value as DemoLanguage)}
              aria-label={copy.languageLabel}
            >
              <option value="vi">Tiếng Việt</option>
              <option value="en">English</option>
            </select>
          </label>
        </div>
      </header>

      {appView === "demo" ? (
        <>
      <section className="demo-hero">
        <PageHeader
          className="hero-copy"
          eyebrow={copy.eyebrow}
          title={copy.title}
          description={copy.description}
        />
        <Card className={`demo-status-card ${demoStatusTone}`}>
          <StatusIndicator
            label={demoLanguage === "vi" ? "Trạng thái hiện tại" : "Current state"}
            value={demoStatusLabel}
            tone={
              demoStatusTone === "complete" || demoStatusTone === "listening"
                ? "success"
                : demoStatusTone === "escalated"
                  ? "danger"
                  : demoStatusTone === "processing"
                    ? "warning"
                    : demoStatusTone === "speaking"
                      ? "accent"
                      : "neutral"
            }
          />
          <p>{demoStatusDescription}</p>
        </Card>
      </section>

      <Alert className="compact-disclaimer" tone="warning">
        {copy.disclaimer}
      </Alert>

      <section className={`demo-layout ${hasSuccessfulConversationTurn ? "conversation-active" : ""}`}>
        <Card className="panel scenario-guidance-panel">
          <div className="panel-header">
            <h2>{copy.scenarioHeading}</h2>
            <p>{copy.scenarioDescription}</p>
          </div>

          <div className="mode-toggle" role="tablist" aria-label="Conversation mode">
            <Button
              role="tab"
              className={conversationMode === "guided" ? "mode-pill active" : "mode-pill"}
              variant="ghost"
              onClick={() => setConversationMode("guided")}
              aria-selected={conversationMode === "guided"}
            >
              Guided Demo
            </Button>
            <Button
              role="tab"
              className={conversationMode === "free" ? "mode-pill active" : "mode-pill"}
              variant="ghost"
              onClick={() => setConversationMode("free")}
              aria-selected={conversationMode === "free"}
            >
              Free Conversation
            </Button>
          </div>

          {!options && !hasScenarioLoadError ? (
            <LoadingState
              className="scenario-state"
              title="Đang tải các tình huống demo…"
              description="Vui lòng chờ trong giây lát để hệ thống nạp kịch bản thử nghiệm."
            />
          ) : null}

          {hasScenarioLoadError ? (
            <ErrorState
              className="scenario-state"
              title="Không thể tải tình huống"
              description="Vui lòng kiểm tra kết nối hoặc cấu hình backend, sau đó thử lại."
              action={
                <Button variant="secondary" onClick={() => void loadDemoOptions()}>
                  Thử lại
                </Button>
              }
            />
          ) : null}

          {conversationMode === "guided" ? (
            <>
              {shouldCompactGuidance ? (
                <div className="guided-compact-summary" aria-live="polite">
                  <div>
                    <span className="guided-disclosure-state">
                      {isGuidanceExpanded ? copy.guidanceExpanded : copy.guidanceCollapsed}
                    </span>
                    <strong>{guidedSummaryText}</strong>
                  </div>
                  <Button
                    variant="secondary"
                    size="sm"
                    aria-controls="guided-demo-panel"
                    aria-expanded={isGuidanceExpanded}
                    onClick={() => setIsGuidanceExpanded((current) => !current)}
                  >
                    {isGuidanceExpanded ? copy.hideGuidance : copy.viewGuidance}
                  </Button>
                </div>
              ) : null}

              <div
                id="guided-demo-panel"
                className={showFullGuidance ? "guided-disclosure open" : "guided-disclosure"}
              >
                <div className="scenario-card-grid">
                  {GUIDED_SCENARIOS.map((scenario) => {
                    const selected = scenario.key === guidedScenarioKey;
                    return (
                      <Button
                        key={scenario.key}
                        type="button"
                        className={`scenario-card ${selected ? "selected" : ""}`}
                        variant="ghost"
                        onClick={() => handleGuidedScenarioSelect(scenario.key)}
                        aria-pressed={selected}
                        aria-label={`Chọn tình huống ${scenario.title}`}
                      >
                        <Badge className="scenario-card-tag" tone="neutral">{scenario.useCaseLabel}</Badge>
                        <strong>{scenario.title}</strong>
                        <p>{scenario.shortDescription}</p>
                        <small>{scenario.steps.length} bước</small>
                      </Button>
                    );
                  })}
                </div>

                <Card className="guided-step-card" tone="default">
                  <div className="guided-step-header">
                    <div>
                      <Badge className="selected-scenario-label" tone="accent">Bước hiện tại</Badge>
                      <strong>
                        {guidedProgressCurrent}/{guidedProgressTotal}
                      </strong>
                    </div>
                    <p>{allGuidedStepsCompleted ? "Đã hoàn thành toàn bộ kịch bản." : selectedGuidedScenario.title}</p>
                  </div>

                  {guidedCurrentStep ? (
                    <>
                      <div className="guided-step-content">
                        <div>
                          <h3>Câu gợi ý</h3>
                          <p>{guidedCurrentStep.suggestedSentence}</p>
                        </div>
                        <div>
                          <h3>Mục đích của bước này</h3>
                          <p>{guidedCurrentStep.purpose}</p>
                        </div>
                      </div>

                      <Alert className="guided-feedback" tone="success">
                        <p>{guidedFeedback || "Hãy nói theo ý của bạn. Không cần lặp lại chính xác câu gợi ý."}</p>
                      </Alert>

                      <div className="guided-progress-list">
                        {selectedGuidedScenario.steps.map((step, index) => {
                          const completed = guidedCompletedSteps.includes(step.id);
                          const current = guidedCurrentStep.id === step.id && !completed;
                          return (
                            <div
                              key={step.id}
                              className={`guided-progress-item ${completed ? "done" : current ? "current" : ""}`}
                            >
                              <span>{index + 1}</span>
                              <div>
                                <strong>{step.suggestedSentence}</strong>
                                <p>{completed ? "Đã hoàn thành" : current ? "Đang chờ bước này" : "Chưa thực hiện"}</p>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </>
                  ) : null}

                  <div className="button-row">
                    <Button
                      variant="secondary"
                      onClick={advanceGuidedStep}
                      disabled={guidedStepIndex >= selectedGuidedScenario.steps.length - 1}
                    >
                      Next Step
                    </Button>
                    <Button variant="ghost" onClick={restartGuidedScenario}>
                      Restart Scenario
                    </Button>
                  </div>
                </Card>
              </div>
            </>
          ) : (
            <>
              <div className="scenario-card-grid">
                {scenarioOptions.map((scenario) => {
                  const selected = scenario.scenario_id === selectedScenario;
                  return (
                    <Button
                      key={scenario.scenario_id}
                      type="button"
                      className={`scenario-card ${selected ? "selected" : ""}`}
                      variant="ghost"
                      onClick={() => handleScenarioCardSelect(scenario)}
                      aria-pressed={selected}
                      aria-label={`Chọn tình huống ${scenario.scenario_name}`}
                    >
                      <Badge className="scenario-card-tag" tone="neutral">{useCaseLabel(scenario.use_case)}</Badge>
                      <strong>{scenario.scenario_name}</strong>
                      <p>{scenario.opening_user_message}</p>
                    </Button>
                  );
                })}
              </div>

              {selectedScenarioDetails ? (
                <Card className="selected-scenario" tone="default">
                  <div>
                    <Badge className="selected-scenario-label" tone="accent">Tình huống đã chọn</Badge>
                    <strong>{selectedScenarioDetails.scenario_name}</strong>
                  </div>
                  <p>{selectedScenarioDetails.opening_user_message}</p>
                </Card>
              ) : (
                options ? (
                  <EmptyState
                    className="scenario-state"
                    title="Chưa có tình huống được chọn"
                    description="Hãy chọn một tình huống để bắt đầu kiểm thử."
                  />
                ) : null
              )}
            </>
          )}

          <div className="button-row">
            <Button
              className="primary-cta"
              onClick={startConversation}
              disabled={!selectedScenarioDetails || conversationReady}
              aria-label="Bắt đầu hội thoại"
            >
              {primaryButtonLabel}
            </Button>
            <Button variant="ghost" onClick={resetConversation}>
              {copy.resetConversation}
            </Button>
          </div>

          {errorMessage && options ? <Alert title="Đã xảy ra lỗi" className="error-box" tone="danger">{errorMessage}</Alert> : null}
        </Card>

        <Card className="panel demo-voice-panel">
          <div className="panel-header">
            <h2>{copy.speakHeading}</h2>
            <p>{copy.speakDescription}</p>
          </div>

          <VoiceStatusIndicator
            label={copy.voiceStatusLabel}
            state={currentVoiceState}
            value={copy.voiceStatus[currentVoiceState]}
          />

          <div className="big-voice-controls">
            <Button
              className={`voice-cta ${isListening ? "live" : ""}`}
              onClick={isListening ? stopListening : startListening}
              disabled={!conversationReady || voiceCaptureStatus === "transcribing"}
              variant="primary"
              size="lg"
              aria-label={isListening ? "Dừng ghi âm lượt nói hiện tại" : "Bắt đầu ghi âm lượt nói"}
              aria-pressed={isListening}
            >
              <MicrophoneIcon />
              <span>{isListening ? copy.stopSpeaking : copy.startSpeaking}</span>
            </Button>
          </div>

          <p className="voice-note">{copy.speakNote}</p>

          {micStatus === "denied" ? (
            <Alert className="error-box" title="Microphone permission needed" tone="warning">
              Vui lòng cho phép trình duyệt dùng microphone, sau đó thử lại.
            </Alert>
          ) : null}

          {latestAssistantResponse ? (
            <Card className="assistant-audio-card">
              <div className="assistant-audio-header">
                <h3>{copy.audioHeading}</h3>
                <Badge tone={latestAssistantResponse.escalated ? "danger" : "neutral"}>
                  {latestAssistantResponse.escalated ? "Needs human support" : copy.latestResponse}
                </Badge>
              </div>
              {assistantAudioUrl ? (
                <audio
                  ref={assistantAudioRef}
                  controls
                  src={assistantAudioUrl}
                  preload="auto"
                >
                  Your browser does not support assistant audio playback.
                </audio>
              ) : (
                <EmptyState
                  title={copy.noAudioTitle}
                  description={copy.noAudioDescription}
                />
              )}
            </Card>
          ) : null}
        </Card>

        <Card className="panel chat-panel">
          <div className="panel-header">
            <h2>{copy.transcriptHeading}</h2>
            <p>{copy.transcriptDescription}</p>
          </div>

          <div className="chat-log">
            {transcript.length === 0 ? (
              <EmptyState
                title={copy.emptyTranscriptTitle}
                description={copy.emptyTranscriptDescription}
              />
            ) : (
              transcript.map((line, index) => (
                <TranscriptMessage
                  key={`${line.role}-${index}`}
                  role={line.role}
                  label={
                    line.role === "assistant"
                      ? copy.assistantLabel
                      : line.role === "user"
                        ? copy.userLabel
                        : copy.guidanceLabel
                  }
                >
                  <p>{line.content}</p>
                </TranscriptMessage>
              ))
            )}
          </div>
        </Card>
      </section>
        </>
      ) : null}

      {appView === "evaluation" ? (
        <StaticInfoPage
          eyebrow="Evaluation Dashboard"
          title="Evaluation summary"
          description="A plain-language view of the test coverage behind the copilot. Summary metrics come first; implementation details stay below."
        >
          <Alert tone="neutral" className="content-summary">
            The latest deterministic evaluation runs show the system preserving state control,
            tool grounding, guardrails, escalation, and committed-memory behavior across text,
            agent, RAG, and Vietnamese voice prototypes.
          </Alert>
          <MetricGrid metrics={EVALUATION_METRICS} />
          <Card className="panel content-section">
            <div className="panel-header">
              <h2>Evaluation coverage</h2>
              <p>Detailed technical coverage by subsystem.</p>
            </div>
            <ResponsiveTable
              columns={["Area", "Summary", "Result", "Evidence"]}
              rows={EVALUATION_ROWS.map((row) => ({
                Area: row.area,
                Summary: row.summary,
                Result: row.result,
                Evidence: row.evidence,
              }))}
            />
          </Card>
        </StaticInfoPage>
      ) : null}

      {appView === "review" ? (
        <StaticInfoPage
          eyebrow="Human Review Queue"
          title="Cases that need a person"
          description="A reviewer-friendly queue view for escalations and sensitive fintech conversations."
        >
          <Alert tone={currentEscalatedResponses.length ? "warning" : "success"} className="content-summary">
            {currentEscalatedResponses.length
              ? `${currentEscalatedResponses.length} current demo response has been marked for human support.`
              : "No active escalated demo responses are waiting in this browser session."}
          </Alert>
          {currentEscalatedResponses.length ? (
            <div className="content-card-grid">
              {currentEscalatedResponses.map((response, index) => (
                <Card key={response.id} className="queue-card">
                  <Badge tone="danger">Needs review</Badge>
                  <h2>Demo escalation {index + 1}</h2>
                  <p>{response.text}</p>
                  <div className="response-history-meta">
                    <Badge tone="neutral">{response.intent}</Badge>
                    <Badge tone={response.guardrailPassed ? "success" : "warning"}>
                      {response.guardrailPassed ? "Guardrail passed" : "Guardrail attention"}
                    </Badge>
                  </div>
                </Card>
              ))}
            </div>
          ) : (
            <EmptyState
              title="Review queue is empty"
              description="Run a hardship, dispute, legal question, complaint, or human-request scenario to create a demo escalation."
            />
          )}
          <Card className="panel content-section">
            <div className="panel-header">
              <h2>Escalation rules reviewers should expect</h2>
              <p>These are deterministic handoff categories, not model opinions.</p>
            </div>
            <ResponsiveTable
              columns={["Category", "Trigger", "Action", "Status"]}
              rows={REVIEW_ROWS.map((row) => ({
                Category: row.category,
                Trigger: row.trigger,
                Action: row.action,
                Status: row.status,
              }))}
            />
          </Card>
        </StaticInfoPage>
      ) : null}

      {appView === "safety" ? (
        <StaticInfoPage
          eyebrow="Safety and Governance"
          title="How the demo stays controlled"
          description="The customer-facing experience is backed by deterministic checks before, during, and after response generation."
        >
          <Alert tone="warning" className="content-summary">
            This project is a synthetic fintech AI demo. It does not use real customer data,
            make financial decisions, give legal advice, or execute banking actions.
          </Alert>
          <div className="content-card-grid">
            {SAFETY_ROWS.map((row) => (
              <Card key={row.layer} className="governance-card">
                <Badge tone="accent">{row.layer}</Badge>
                <h2>{row.plain}</h2>
                <p>{row.detail}</p>
              </Card>
            ))}
          </div>
          <Card className="panel content-section">
            <div className="panel-header">
              <h2>Safety hierarchy</h2>
              <p>Plain-language summary first; technical controls second.</p>
            </div>
            <ResponsiveTable
              columns={["Layer", "Plain summary", "Technical detail"]}
              rows={SAFETY_ROWS.map((row) => ({
                Layer: row.layer,
                "Plain summary": row.plain,
                "Technical detail": row.detail,
              }))}
            />
          </Card>
        </StaticInfoPage>
      ) : null}

      {appView === "architecture" ? (
        <StaticInfoPage
          eyebrow="Architecture"
          title="Modular fintech voice architecture"
          description="The voice interface sits on top of the same governed text, state, tool, RAG, guardrail, and escalation engine."
        >
          <Alert tone="neutral" className="content-summary">
            The key design choice is modular control: speech is an interface layer, while
            the state machine, tools, RAG, guardrails, and escalation remain authoritative.
          </Alert>
          <div className="architecture-flow" aria-label="Architecture flow">
            {ARCHITECTURE_STEPS.map((step, index) => (
              <div key={step} className="architecture-step">
                <Badge tone="neutral">{index + 1}</Badge>
                <strong>{step}</strong>
              </div>
            ))}
          </div>
          <div className="content-card-grid">
            <Card className="governance-card">
              <Badge tone="accent">Why modular</Badge>
              <h2>Auditability beats magic for regulated fintech.</h2>
              <p>Every turn can expose transcript, state, intent, tool calls, policy context, guardrails, escalation, and latency.</p>
            </Card>
            <Card className="governance-card">
              <Badge tone="accent">What stays deterministic</Badge>
              <h2>State transitions and escalation are not delegated to the model.</h2>
              <p>Agents and LLMs can assist with planning and wording, but validation remains in the deterministic control path.</p>
            </Card>
          </div>
        </StaticInfoPage>
      ) : null}

      {appView === "about" ? (
        <StaticInfoPage
          eyebrow="About Project"
          title="Vietnamese Voice AI Fintech Copilot"
          description="A portfolio-grade synthetic fintech copilot focused on safe voice interaction, deterministic control, and measurable evaluation."
        >
          <div className="content-card-grid">
            {ABOUT_HIGHLIGHTS.map((highlight) => (
              <Card key={highlight} className="governance-card">
                <Badge tone="success">Project highlight</Badge>
                <h2>{highlight}</h2>
              </Card>
            ))}
          </div>
          <Card className="panel content-section">
            <div className="panel-header">
              <h2>Scope boundary</h2>
              <p>What this project intentionally does and does not claim.</p>
            </div>
            <ResponsiveTable
              columns={["Included", "Not included", "Reason"]}
              rows={[
                {
                  Included: "Synthetic customer scenarios",
                  "Not included": "Real customer data",
                  Reason: "Public demo safety and privacy.",
                },
                {
                  Included: "Governed voice and text prototypes",
                  "Not included": "Real banking actions",
                  Reason: "No lending, repayment, or collections execution.",
                },
                {
                  Included: "Evaluation dashboards and traces",
                  "Not included": "Production compliance certification",
                  Reason: "This is a portfolio/research demo, not a bank deployment.",
                },
              ]}
            />
          </Card>
        </StaticInfoPage>
      ) : null}

      {appView === "technical" ? (
        <section className="technical-workspace" aria-label="Technical View">
          <div className="technical-workspace-header">
            <div>
              <Badge tone="accent">Technical View</Badge>
              <h2>Copilot Trace Workspace</h2>
              <p>
                Structured trace review for state, agents, tools, RAG, guardrails, escalation,
                memory, and latency. Secrets and access tokens are never displayed.
              </p>
            </div>
            <Button variant="secondary" onClick={() => setAppView("demo")}>
              Back to Demo Mode
            </Button>
          </div>

          <Card className="panel technical-controls">
            <div className="panel-header">
              <h2>Technical Controls</h2>
              <p>Debug controls for synthetic sessions. These do not expose LiveKit secrets or API keys.</p>
            </div>

            <div className="technical-control-grid">
              <label className="field">
                <span>Synthetic customer</span>
                <select
                  value={selectedCustomer}
                  onChange={(event) => {
                    const nextCustomer = event.target.value;
                    setSelectedCustomer(nextCustomer);
                    const matchingScenario = options?.scenarios.find(
                      (scenario) => scenario.customer_id === nextCustomer,
                    );
                    if (matchingScenario) {
                      setSelectedScenario(matchingScenario.scenario_id);
                      resetSessionForSelection(matchingScenario);
                    } else {
                      setSelectedScenario("");
                      resetSessionForSelection(null);
                    }
                  }}
                >
                  {(options?.customers ?? []).map((customer) => (
                    <option key={customer.customer_id} value={customer.customer_id}>
                      {customer.customer_id} · {customer.customer_segment}
                    </option>
                  ))}
                </select>
              </label>

              <label className="field">
                <span>Scenario</span>
                <select
                  value={selectedScenario}
                  onChange={(event) => {
                    const nextScenarioId = event.target.value;
                    const nextScenario =
                      options?.scenarios.find((scenario) => scenario.scenario_id === nextScenarioId) ??
                      null;
                    setSelectedScenario(nextScenarioId);
                    resetSessionForSelection(nextScenario);
                  }}
                >
                  {scenarioOptions.map((scenario) => (
                    <option key={scenario.scenario_id} value={scenario.scenario_id}>
                      {scenario.scenario_name} · {scenario.use_case}
                    </option>
                  ))}
                </select>
              </label>

              <label className="field">
                <span>Participant label</span>
                <input
                  value={participantLabel}
                  onChange={(event) => setParticipantLabel(event.target.value)}
                  placeholder="web_reviewer"
                />
              </label>

              <label className="field">
                <span>Demo password (optional)</span>
                <input
                  type="password"
                  value={demoPassword}
                  onChange={(event) => setDemoPassword(event.target.value)}
                  placeholder="Required only if DEMO_PASSWORD is enabled"
                />
              </label>
            </div>

            <div className="button-row">
              <Button onClick={startDemoSession}>Start demo voice session</Button>
              <Button variant="secondary" onClick={() => void joinRoom()} disabled={!session}>
                Join LiveKit room
              </Button>
              <Button variant="secondary" onClick={() => void loadDemoOptions()}>
                Reload demo options
              </Button>
            </div>
          </Card>

          <div className="technical-grid">
            <Card className="panel technical-section">
              <div className="panel-header">
                <Badge tone="neutral">1</Badge>
                <h2>Conversation State and Intent</h2>
                <p>State machine position, intent classification, and client-side session status.</p>
              </div>
              <div className="technical-kv-grid">
                <div><span>Previous state</span><strong>{textValue(trace?.previous_state)}</strong></div>
                <div><span>Current state</span><strong>{textValue(trace?.current_state ?? session?.initial_state)}</strong></div>
                <div><span>Intent</span><strong>{textValue(intentResult.intent)}</strong></div>
                <div><span>Use case</span><strong>{textValue(intentResult.use_case ?? selectedScenarioDetails?.use_case)}</strong></div>
                <div><span>Confidence</span><strong>{textValue(intentResult.confidence)}</strong></div>
                <div><span>Risk level</span><strong>{textValue(riskResult.risk_level)}</strong></div>
                <div><span>Session</span><strong>{textValue(session?.session_id)}</strong></div>
                <div><span>Room status</span><strong>{roomStatus}</strong></div>
                <div><span>Mic permission</span><strong>{micStatus}</strong></div>
                <div><span>Voice capture</span><strong>{voiceCaptureStatus}</strong></div>
              </div>
              <div className="streaming-block">
                <div className="streaming-block-header">
                  <h3>Partial / Final Transcript</h3>
                  <Badge tone="neutral">{streamingStatus}</Badge>
                </div>
                <p className="partial-transcript">
                  {partialTranscript || "No partial transcript yet. Start listening to begin a turn."}
                </p>
              </div>
            </Card>

            <Card className="panel technical-section">
              <div className="panel-header">
                <Badge tone="neutral">2</Badge>
                <h2>Agent Routing</h2>
                <p>Supervisor/specialist routing and compliance-agent result.</p>
              </div>
              <div className="technical-kv-grid">
                <div><span>Agents enabled</span><strong>{textValue(agentOutput.enabled)}</strong></div>
                <div><span>Selected agent</span><strong>{textValue(trace?.selected_agent ?? agentOutput.selected_agent)}</strong></div>
                <div><span>Route reason</span><strong>{textValue(trace?.agent_route_reason ?? agentOutput.agent_route_reason)}</strong></div>
                <div><span>Route</span><strong>{textValue(agentOutput.route)}</strong></div>
                <div><span>Compliance passed</span><strong>{textValue(complianceAgentResult.passed)}</strong></div>
                <div><span>Compliance status</span><strong>{textValue(complianceAgentResult.status ?? complianceAgentResult.reason)}</strong></div>
              </div>
              <details className="technical-disclosure">
                <summary>Response plan</summary>
                <pre>{jsonBlock(agentResponsePlan)}</pre>
              </details>
            </Card>

            <Card className="panel technical-section">
              <div className="panel-header">
                <Badge tone="neutral">3</Badge>
                <h2>Tool Calls</h2>
                <p>Deterministic tools invoked by the governed orchestrator.</p>
              </div>
              {toolCalls.length === 0 ? (
                <EmptyState title="No tool calls yet." description="Run a user turn to populate tool execution." />
              ) : (
                <div className="technical-list">
                  {toolCalls.map((toolName) => (
                    <details key={toolName} className="technical-disclosure">
                      <summary>{toolName}</summary>
                      <pre>{jsonBlock(toolResults[toolName] ?? { status: "No structured output captured for this tool." })}</pre>
                    </details>
                  ))}
                </div>
              )}
            </Card>

            <Card className="panel technical-section">
              <div className="panel-header">
                <Badge tone="neutral">4</Badge>
                <h2>RAG Retrieval</h2>
                <p>Policy retrieval status and retrieved policy chunks.</p>
              </div>
              <div className="technical-kv-grid">
                <div><span>Enabled</span><strong>{textValue(retrievedPolicies.enabled)}</strong></div>
                <div><span>Backend</span><strong>{textValue(retrievedPolicies.backend)}</strong></div>
                <div><span>Success</span><strong>{textValue(retrievedPolicies.success)}</strong></div>
                <div><span>Chunk count</span><strong>{retrievedChunks.length}</strong></div>
              </div>
              <p className="technical-query">{textValue(retrievedPolicies.query, "No retrieval query yet.")}</p>
              {retrievedChunks.length ? (
                <div className="technical-list">
                  {retrievedChunks.map((chunk, index) => {
                    const chunkRecord = asRecord(chunk);
                    return (
                      <Card key={`${chunkRecord.policy_id ?? "policy"}-${index}`} className="technical-mini-card">
                        <div className="response-history-meta">
                          <Badge tone="accent">{textValue(chunkRecord.policy_id, `Policy ${index + 1}`)}</Badge>
                          <Badge tone="neutral">{textValue(chunkRecord.source_file)}</Badge>
                          <Badge tone="neutral">score {textValue(chunkRecord.score)}</Badge>
                        </div>
                        <p>{textValue(chunkRecord.chunk_text)}</p>
                      </Card>
                    );
                  })}
                </div>
              ) : (
                <EmptyState title="No retrieved policy chunks." description={textValue(retrievedPolicies.fallback_reason, "RAG has not returned policy context yet.")} />
              )}
            </Card>

            <Card className="panel technical-section">
              <div className="panel-header">
                <Badge tone="neutral">5</Badge>
                <h2>Guardrails</h2>
                <p>Input and output safety decisions for the latest turn.</p>
              </div>
              <div className="technical-kv-grid">
                <div><span>Input safe</span><strong>{textValue(inputGuardrailResult.safe_to_continue)}</strong></div>
                <div><span>Input risk detected</span><strong>{textValue(inputGuardrailResult.risk_detected)}</strong></div>
                <div><span>Output passed</span><strong>{textValue(guardrailResult.passed)}</strong></div>
                <div><span>Safe response required</span><strong>{textValue(guardrailResult.safe_response_required)}</strong></div>
                <div><span>Violations</span><strong>{textValue(guardrailResult.violations)}</strong></div>
                <div><span>Required action</span><strong>{textValue(inputGuardrailResult.required_action)}</strong></div>
              </div>
            </Card>

            <Card className="panel technical-section">
              <div className="panel-header">
                <Badge tone="neutral">6</Badge>
                <h2>Escalation</h2>
                <p>Risk result, human support status, and escalation ticket metadata.</p>
              </div>
              <div className="technical-kv-grid">
                <div><span>Escalation status</span><strong>{escalationStatus}</strong></div>
                <div><span>Risk detected</span><strong>{textValue(riskResult.risk_detected)}</strong></div>
                <div><span>Risk types</span><strong>{textValue(riskResult.risk_types)}</strong></div>
                <div><span>Human team</span><strong>{textValue(riskResult.human_team ?? escalationTicket.human_team)}</strong></div>
                <div><span>Ticket status</span><strong>{textValue(escalationTicket.ticket_status)}</strong></div>
                <div><span>Ticket ID</span><strong>{textValue(escalationTicket.ticket_id)}</strong></div>
              </div>
            </Card>

            <Card className="panel technical-section trace-panel">
              <div className="panel-header">
                <Badge tone="neutral">7</Badge>
                <h2>Memory</h2>
                <p>Ephemeral turn memory and committed conversation memory are shown separately.</p>
              </div>
              <div className="memory-layer-grid">
                <div>
                  <h3>Ephemeral Turn Memory</h3>
                  <pre>{jsonBlock(memoryLayerPayload("ephemeral_turn_memory"))}</pre>
                </div>
                <div>
                  <h3>Committed Conversation Memory</h3>
                  <pre>{jsonBlock(memoryLayerPayload("committed_conversation_memory"))}</pre>
                </div>
              </div>
            </Card>

            <Card className="panel technical-section">
              <div className="panel-header">
                <Badge tone="neutral">8</Badge>
                <h2>Latency</h2>
                <p>Client and orchestrator timing for the latest turn.</p>
              </div>
              <div className="latency-grid">
                <div className="latency-item"><span>First partial</span><strong>{formatLatencyValue(latency.firstPartialTranscriptMs)}</strong></div>
                <div className="latency-item"><span>Final transcript</span><strong>{formatLatencyValue(latency.finalTranscriptMs)}</strong></div>
                <div className="latency-item"><span>Agent response</span><strong>{formatLatencyValue(latency.agentMs)}</strong></div>
                <div className="latency-item"><span>TTS</span><strong>{formatLatencyValue(latency.ttsMs)}</strong></div>
                <div className="latency-item"><span>Total</span><strong>{formatLatencyValue(latency.totalMs)}</strong></div>
                <div className="latency-item"><span>Bottleneck</span><strong>{latency.bottleneckStage}</strong></div>
                <div className="latency-item"><span>Intent classification</span><strong>{textValue(traceLatency.intent_classification_ms, "--")} ms</strong></div>
                <div className="latency-item"><span>Risk detection</span><strong>{textValue(traceLatency.risk_detection_ms, "--")} ms</strong></div>
                <div className="latency-item"><span>Tool calls</span><strong>{textValue(traceLatency.tool_call_ms, "--")} ms</strong></div>
                <div className="latency-item"><span>RAG retrieval</span><strong>{textValue(traceLatency.rag_retrieval_ms, "--")} ms</strong></div>
                <div className="latency-item"><span>Backend TTS</span><strong>{textValue(traceTtsLatency.tts_generation_ms, "--")} ms</strong></div>
                <div className="latency-item"><span>First audio response</span><strong>{textValue(traceTtsLatency.first_audio_response_ms, "--")} ms</strong></div>
              </div>
              <div className="timeline-list">
                {timeline.length === 0 ? (
                  <EmptyState title="No timeline events yet." description="Session lifecycle milestones will appear here as the conversation progresses." />
                ) : (
                  timeline.map((entry) => (
                    <Card key={entry.id} className="timeline-item">
                      <div className="timeline-meta">
                        <strong>{entry.title}</strong>
                        <Badge tone="neutral">{entry.at}</Badge>
                      </div>
                      <p>{entry.detail}</p>
                    </Card>
                  ))
                )}
              </div>
            </Card>

            <Card className="panel technical-section trace-panel">
              <div className="panel-header">
                <Badge tone="neutral">9</Badge>
                <h2>Raw JSON</h2>
                <p>Full sanitized technical payload. Secret-like fields are redacted and this panel is collapsed by default.</p>
              </div>
              <details className="technical-disclosure raw-json-disclosure">
                <summary>Open sanitized raw JSON</summary>
                <pre>{jsonBlock(rawTechnicalPayload)}</pre>
              </details>
            </Card>
          </div>

          <Card className="panel">
            <div className="panel-header">
              <h2>Manual Transcript Input</h2>
              <p>Directly test text turns against the same backend session.</p>
            </div>
            <label className="field">
              <span>Transcript input</span>
              <textarea
                value={transcriptInput}
                onChange={(event) => setTranscriptInput(event.target.value)}
                placeholder="Example: Toi bi tre han bao nhieu ngay?"
                rows={4}
              />
            </label>
            <div className="button-row">
              <Button onClick={sendTranscriptTurn} disabled={!session}>
                Send transcript turn
              </Button>
            </div>
          </Card>

          <Card className="panel">
            <div className="panel-header">
              <h2>Assistant Response History</h2>
              <p>Saved assistant responses and generated audio for the current synthetic session.</p>
            </div>
            <div className="response-history">
              {assistantResponses.length === 0 ? (
                <EmptyState
                  title="No assistant responses yet."
                  description="Assistant replies and audio playback history will appear here."
                />
              ) : (
                assistantResponses.map((response, index) => (
                  <Card key={response.id} className="response-history-item">
                    <div className="response-history-meta">
                      <Badge tone="neutral">Response {index + 1}</Badge>
                      <Badge tone="neutral">{response.intent}</Badge>
                      <Badge tone={response.escalated ? "danger" : "neutral"}>
                        {response.escalated ? "Escalated" : "No escalation"}
                      </Badge>
                      <Badge tone={response.guardrailPassed ? "success" : "warning"}>
                        {response.guardrailPassed ? "Guardrail passed" : "Guardrail blocked"}
                      </Badge>
                    </div>
                    <p>{response.text}</p>
                    {response.audioUrl ? (
                      <audio controls src={response.audioUrl} preload="metadata">
                        Your browser does not support assistant audio playback.
                      </audio>
                    ) : (
                      <EmptyState
                        title="No audio generated"
                        description="This assistant response does not have a playable audio file."
                      />
                    )}
                  </Card>
                ))
              )}
            </div>
          </Card>
        </section>
      ) : null}
    </main>
  );
}
