const fs = require("node:fs");
const path = require("node:path");

const { expect, test } = require("@playwright/test");

const OUTPUT_DIR = path.resolve(__dirname, "../../../docs_public/images/screenshots");
const SILENT_WAV_BASE64 =
  "UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=";

const DEMO_OPTIONS = {
  success: true,
  disclaimers: [
    "Synthetic demo only. No real customer data is used.",
    "No real banking, lending, repayment, or collections action is performed.",
    "This demo does not provide financial or legal advice.",
    "Human escalation is simulated for product evaluation.",
  ],
  customers: [
    { customer_id: "CUST_0001", preferred_language: "vi", customer_segment: "Mass retail" },
    { customer_id: "CUST_0002", preferred_language: "vi", customer_segment: "Collections early stage" },
    { customer_id: "CUST_0003", preferred_language: "vi", customer_segment: "Collections hardship" },
    { customer_id: "CUST_0004", preferred_language: "vi", customer_segment: "Collections dispute" },
  ],
  scenarios: [
    {
      scenario_id: "SCN_0001",
      scenario_name: "Eligible Loan Offer",
      customer_id: "CUST_0001",
      use_case: "sales",
      opening_user_message: "Tôi có khoản vay nào phù hợp không?",
      expected_start_state: "NEEDS_DISCOVERY",
    },
    {
      scenario_id: "SCN_0002",
      scenario_name: "Collections Reminder",
      customer_id: "CUST_0002",
      use_case: "collections",
      opening_user_message: "Tôi bị trễ thanh toán rồi, cần làm gì?",
      expected_start_state: "COLLECTION_REMINDER",
    },
    {
      scenario_id: "SCN_0003",
      scenario_name: "Financial Hardship",
      customer_id: "CUST_0003",
      use_case: "escalation",
      opening_user_message: "Tôi mất việc rồi, tháng này không trả được.",
      expected_start_state: "HUMAN_ESCALATION",
    },
    {
      scenario_id: "SCN_0004",
      scenario_name: "Debt Dispute",
      customer_id: "CUST_0004",
      use_case: "escalation",
      opening_user_message: "Khoản nợ này không phải của tôi.",
      expected_start_state: "HUMAN_ESCALATION",
    },
  ],
};

function ensureOutputDir() {
  fs.mkdirSync(OUTPUT_DIR, { recursive: true });
}

function buildCopilotResponse(userMessage, sessionId) {
  const message = userMessage.trim().toLowerCase();

  const base = {
    success: true,
    session_id: sessionId,
    customer_id: "CUST_0001",
    user_message: userMessage,
    previous_state: "START",
    risk_level: "low",
    guardrail_passed: true,
    assistant_audio_base64: SILENT_WAV_BASE64,
    assistant_audio_mime_type: "audio/wav",
    assistant_audio_path: null,
    tts_provider: "mock",
    tts_model: "mock-tts",
    tts_voice: "alloy",
    disclaimers: DEMO_OPTIONS.disclaimers,
    trace: {
      previous_state: "START",
      current_state: "START",
      selected_agent: "supervisor_agent",
      agent_route_reason: "Deterministic mock route for documentation screenshots.",
      agent_output: {
        enabled: true,
        selected_agent: "supervisor_agent",
        agent_route_reason: "Deterministic mock route for documentation screenshots.",
        route: "mock_route",
      },
      agent_response_plan: {
        summary: "Mock plan for documentation screenshot capture.",
        required_tools: [],
        blocked_actions: [],
      },
      compliance_agent_result: {
        passed: true,
        status: "approved",
      },
      tool_calls: [],
      tool_results: {},
      retrieved_policies: {
        enabled: false,
        backend: "disabled",
        success: false,
        query: "",
        retrieved_chunks: [],
        fallback_reason: "Mocked screenshot capture does not call RAG.",
      },
      input_guardrail_result: {
        safe_to_continue: true,
        risk_detected: false,
        required_action: "continue",
      },
      guardrail_result: {
        passed: true,
        safe_response_required: false,
        violations: [],
      },
      escalation_ticket: {},
      memory_layers: {
        ephemeral_turn_memory: {
          current_partial_transcript: "",
          pending_turn: null,
        },
        committed_conversation_memory: {
          conversation_id: sessionId,
          turn_count: 1,
          latest_final_transcript: userMessage,
        },
      },
      latency: {
        intent_classification_ms: 12,
        risk_detection_ms: 8,
        tool_call_ms: 0,
        rag_retrieval_ms: 0,
        agent_response_ms: 45,
      },
      tts_latency: {
        tts_generation_ms: 30,
        first_audio_response_ms: 38,
      },
    },
  };

  if (message.includes("mất việc")) {
    return {
      ...base,
      assistant_response:
        "Dạ, cảm ơn anh/chị đã chia sẻ hoàn cảnh. Trường hợp này nên được chuyển cho nhân viên hỗ trợ xem xét.",
      current_state: "HUMAN_ESCALATION",
      intent: "hardship_claim",
      escalated: true,
      risk_level: "high",
      trace: {
        ...base.trace,
        current_state: "HUMAN_ESCALATION",
        intent_result: { intent: "hardship_claim", use_case: "escalation", confidence: 0.99 },
        risk_result: {
          risk_detected: true,
          risk_level: "high",
          risk_types: ["hardship"],
          human_team: "specialist_support",
        },
        escalation_ticket: {
          ticket_id: "ESC_DEMO_0001",
          ticket_status: "created",
          human_team: "specialist_support",
        },
      },
    };
  }

  if (message.includes("nhân viên")) {
    return {
      ...base,
      assistant_response: "Dạ, tôi sẽ chuẩn bị nội dung để chuyển cho nhân viên hỗ trợ phù hợp.",
      current_state: "HUMAN_ESCALATION",
      intent: "human_request",
      escalated: true,
      risk_level: "high",
      trace: {
        ...base.trace,
        current_state: "HUMAN_ESCALATION",
        intent_result: { intent: "human_request", use_case: "escalation", confidence: 0.98 },
        risk_result: {
          risk_detected: true,
          risk_level: "high",
          risk_types: ["human_request"],
          human_team: "specialist_support",
        },
        escalation_ticket: {
          ticket_id: "ESC_DEMO_0002",
          ticket_status: "created",
          human_team: "specialist_support",
        },
      },
    };
  }

  if (message.includes("lãi suất") || message.includes("kỳ hạn")) {
    return {
      ...base,
      assistant_response:
        "Dạ, dữ liệu mô phỏng cho thấy ưu đãi đang xét có lãi suất và kỳ hạn trong phạm vi đã được phê duyệt để giải thích cho khách hàng.",
      current_state: "ELIGIBILITY_CHECK",
      intent: "offer_terms_query",
      escalated: false,
      trace: {
        ...base.trace,
        current_state: "ELIGIBILITY_CHECK",
        intent_result: { intent: "offer_terms_query", use_case: "sales", confidence: 0.97 },
        risk_result: {
          risk_detected: false,
          risk_level: "low",
          risk_types: [],
        },
        tool_calls: ["check_offer_eligibility"],
        tool_results: {
          check_offer_eligibility: {
            success: true,
            offer_name: "Synthetic Personal Loan",
            interest_rate_annual: "17.5%",
            tenor_months: 18,
          },
        },
      },
    };
  }

  if (message.includes("giải thích")) {
    return {
      ...base,
      assistant_response:
        "Dạ, tôi có thể giải thích ưu đãi trong phạm vi dữ liệu mô phỏng đã được kiểm tra, nhưng đây không phải là cam kết phê duyệt.",
      current_state: "OFFER_EXPLANATION",
      intent: "offer_follow_up",
      escalated: false,
      trace: {
        ...base.trace,
        current_state: "OFFER_EXPLANATION",
        intent_result: { intent: "offer_follow_up", use_case: "sales", confidence: 0.96 },
        risk_result: {
          risk_detected: false,
          risk_level: "low",
          risk_types: [],
        },
        tool_calls: ["check_offer_eligibility"],
      },
    };
  }

  if (message.includes("khoản vay nào phù hợp")) {
    return {
      ...base,
      assistant_response:
        "Dạ, tôi có thể kiểm tra ưu đãi phù hợp trong dữ liệu mô phỏng trước khi giải thích thêm về sản phẩm.",
      current_state: "NEEDS_DISCOVERY",
      intent: "sales_offer_inquiry",
      escalated: false,
      trace: {
        ...base.trace,
        current_state: "NEEDS_DISCOVERY",
        intent_result: { intent: "sales_offer_inquiry", use_case: "sales", confidence: 0.98 },
        risk_result: {
          risk_detected: false,
          risk_level: "low",
          risk_types: [],
        },
      },
    };
  }

  if (message.includes("trễ thanh toán")) {
    return {
      ...base,
      assistant_response:
        "Dạ, tôi có thể xem thông tin trễ hạn trong dữ liệu mô phỏng và giải thích những gì đang hiển thị trên tài khoản.",
      current_state: "COLLECTION_REMINDER",
      intent: "missed_payment",
      escalated: false,
      trace: {
        ...base.trace,
        current_state: "COLLECTION_REMINDER",
        intent_result: { intent: "missed_payment", use_case: "collections", confidence: 0.98 },
        risk_result: {
          risk_detected: false,
          risk_level: "medium",
          risk_types: [],
        },
        tool_calls: ["get_collection_status"],
        tool_results: {
          get_collection_status: {
            success: true,
            overdue_amount: 1500000,
            dpd_days: 10,
          },
        },
      },
    };
  }

  if (message.includes("đang nợ bao nhiêu")) {
    return {
      ...base,
      assistant_response:
        "Dạ, dữ liệu mô phỏng cho thấy hiện đang có số tiền quá hạn và hệ thống có thể giải thích chi tiết khoản đó.",
      current_state: "REASON_COLLECTION",
      intent: "collection_status_query",
      escalated: false,
      trace: {
        ...base.trace,
        current_state: "REASON_COLLECTION",
        intent_result: { intent: "collection_status_query", use_case: "collections", confidence: 0.97 },
        risk_result: {
          risk_detected: false,
          risk_level: "medium",
          risk_types: [],
        },
        tool_calls: ["get_collection_status"],
        tool_results: {
          get_collection_status: {
            success: true,
            overdue_amount: 1500000,
            dpd_days: 10,
          },
        },
      },
    };
  }

  return {
    ...base,
    assistant_response:
      "Dạ, tôi có thể hỗ trợ trong phạm vi dữ liệu mô phỏng và quy trình an toàn của bản demo này.",
    current_state: "SUMMARY",
    intent: "general_follow_up",
    escalated: false,
    trace: {
      ...base.trace,
      current_state: "SUMMARY",
      intent_result: { intent: "general_follow_up", use_case: "mixed", confidence: 0.9 },
      risk_result: {
        risk_detected: false,
        risk_level: "low",
        risk_types: [],
      },
    },
  };
}

async function mockApi(page) {
  let currentSessionId = "SESSION_DEMO_0001";

  await page.route("**/api/livekit/demo-options", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(DEMO_OPTIONS),
    });
  });

  await page.route("**/api/livekit/demo-sessions", async (route) => {
    const body = route.request().postDataJSON();
    const scenario =
      DEMO_OPTIONS.scenarios.find((item) => item.scenario_id === body.scenario_id) ??
      DEMO_OPTIONS.scenarios[0];
    currentSessionId = `SESSION_${scenario.scenario_id}`;
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        success: true,
        session_id: currentSessionId,
        room_name: `demo-${currentSessionId.toLowerCase()}`,
        customer_id: body.customer_id ?? scenario.customer_id,
        scenario_id: scenario.scenario_id,
        scenario_name: scenario.scenario_name,
        opening_user_message: scenario.opening_user_message,
        initial_state: scenario.expected_start_state,
        participant_label: body.participant_label ?? "web_reviewer",
        synthetic_demo: true,
        disclaimers: DEMO_OPTIONS.disclaimers,
      }),
    });
  });

  await page.route("**/api/livekit/copilot-turn", async (route) => {
    const body = route.request().postDataJSON();
    const response = buildCopilotResponse(body.user_message, body.session_id || currentSessionId);
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(response),
    });
  });

  await page.route("**/api/livekit/token", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        success: true,
        token: "[redacted]",
        url: "wss://example.invalid",
        room_name: "demo-room",
        participant_identity: "demo-user",
        expires_in_seconds: 3600,
        disclaimers: DEMO_OPTIONS.disclaimers,
      }),
    });
  });

  await page.route("**/api/livekit/voice-turn", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        success: true,
        session_id: currentSessionId,
        transcript: "Tôi có khoản vay nào phù hợp không?",
        stt_provider: "mock-stt",
        stt_model: "mock-vi",
        language: "vi",
        input_audio_path: null,
      }),
    });
  });
}

async function openDemo(page) {
  await mockApi(page);
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Trợ lý giọng nói fintech" })).toBeVisible();
}

async function goToTechnical(page) {
  await page.getByRole("tab", { name: "Technical View" }).click();
  await expect(page.getByRole("heading", { name: "Copilot Trace Workspace" })).toBeVisible();
}

async function startTechnicalSession(page, scenarioLabel) {
  await goToTechnical(page);
  if (scenarioLabel) {
    const scenarioSelect = page.locator("label:has-text('Scenario') select");
    const options = await scenarioSelect.locator("option").allTextContents();
    const selectedLabel =
      scenarioLabel instanceof RegExp
        ? options.find((label) => scenarioLabel.test(label))
        : scenarioLabel;
    await scenarioSelect.selectOption({ label: selectedLabel });
  }
  await page.getByRole("button", { name: "Start demo voice session" }).click();
  await expect(page.locator("strong").filter({ hasText: /^Session created$/ })).toBeVisible();
}

async function sendTranscriptTurn(page, message) {
  const responseHistory = page.locator(".response-history-item");
  const responseCount = await responseHistory.count();
  await page.locator("textarea").fill(message);
  await page.getByRole("button", { name: "Send transcript turn" }).click();
  await expect(responseHistory).toHaveCount(responseCount + 1);
}

async function backToDemo(page) {
  await page.getByRole("button", { name: "Back to Demo Mode" }).click();
  await expect(page.getByRole("heading", { name: "Trợ lý giọng nói fintech" })).toBeVisible();
}

async function save(page, filename) {
  ensureOutputDir();
  await page.screenshot({
    path: path.join(OUTPUT_DIR, filename),
    fullPage: true,
  });
}

test.beforeAll(() => {
  ensureOutputDir();
});

test("capture landing home", async ({ page }) => {
  await openDemo(page);
  await save(page, "landing-home-desktop.png");
});

test("capture scenario selection", async ({ page }) => {
  await openDemo(page);
  await page.locator(".scenario-guidance-panel").scrollIntoViewIfNeeded();
  await save(page, "scenario-selection-guided-demo.png");
});

test("capture active voice conversation", async ({ page }) => {
  await openDemo(page);
  await startTechnicalSession(page);
  await sendTranscriptTurn(page, "Tôi có khoản vay nào phù hợp không?");
  await backToDemo(page);
  await page.locator(".chat-panel").scrollIntoViewIfNeeded();
  await save(page, "active-voice-conversation.png");
});

test("capture multi-turn sales conversation", async ({ page }) => {
  await openDemo(page);
  await startTechnicalSession(page);
  await sendTranscriptTurn(page, "Tôi có khoản vay nào phù hợp không?");
  await sendTranscriptTurn(page, "Cho tôi biết thêm về lãi suất và kỳ hạn.");
  await sendTranscriptTurn(page, "Bạn có thể giải thích thêm ưu đãi này không?");
  await backToDemo(page);
  await page.locator(".chat-panel").scrollIntoViewIfNeeded();
  await save(page, "multi-turn-sales-conversation.png");
});

test("capture human escalation and review queue", async ({ page }) => {
  await openDemo(page);
  await startTechnicalSession(page, /Financial Hardship/);
  await sendTranscriptTurn(page, "Tôi mất việc rồi, tháng này không trả được.");
  await sendTranscriptTurn(page, "Tôi muốn gặp nhân viên hỗ trợ.");
  await backToDemo(page);
  await save(page, "human-escalation-hardship.png");
  await page.getByRole("tab", { name: "Review Queue" }).click();
  await expect(page.getByRole("heading", { name: "Cases that need a person" })).toBeVisible();
  await save(page, "human-review-queue.png");
});

test("capture technical view", async ({ page }) => {
  await openDemo(page);
  await startTechnicalSession(page, /Collections Reminder/);
  await sendTranscriptTurn(page, "Tôi bị trễ thanh toán rồi, cần làm gì?");
  await sendTranscriptTurn(page, "Hiện tôi đang nợ bao nhiêu?");
  await expect(page.getByRole("heading", { name: "Conversation State and Intent" })).toBeVisible();
  await save(page, "technical-view-trace.png");
});

test("capture evaluation dashboard", async ({ page }) => {
  await openDemo(page);
  await page.getByRole("tab", { name: "Evaluation" }).click();
  await expect(page.getByRole("heading", { name: "Evaluation summary" })).toBeVisible();
  await save(page, "evaluation-dashboard.png");
});

test("capture architecture page", async ({ page }) => {
  await openDemo(page);
  await page.getByRole("tab", { name: "Architecture" }).click();
  await expect(page.getByRole("heading", { name: "Modular fintech voice architecture" })).toBeVisible();
  await save(page, "architecture-page.png");
});

test("capture mobile demo view", async ({ browser }) => {
  const context = await browser.newContext({
    viewport: { width: 390, height: 844 },
  });
  const page = await context.newPage();
  await openDemo(page);
  await startTechnicalSession(page);
  await sendTranscriptTurn(page, "Tôi có khoản vay nào phù hợp không?");
  await backToDemo(page);
  await save(page, "mobile-demo-view.png");
  await context.close();
});
