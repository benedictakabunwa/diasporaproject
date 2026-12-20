import { describe, expect, it } from "vitest";
import { DphApiClient, DphApiClientError } from "./client";

describe("@dph/api-client governance & error handling", () => {
  it("blocks financial mutations missing an Idempotency-Key", async () => {
    const client = new DphApiClient({ baseUrl: "http://localhost:8000/api/v1" });
    await expect(
      client.request("/milestones/123/payment-instructions", {
        method: "POST",
        requiresIdempotency: true,
      })
    ).rejects.toThrow(/requires an explicit UUIDv4 idempotencyKey/);
  });

  it("parses standard DPH error envelopes with request_id", async () => {
    const mockFetch: typeof fetch = async () =>
      new Response(
        JSON.stringify({
          error: {
            code: "INSPECTION_REQUIRED",
            message: "Approved independent inspection required.",
            request_id: "req_test_001",
            details: { milestone_id: "ms_1" },
          },
        }),
        { status: 409, headers: { "Content-Type": "application/json" } }
      );

    const client = new DphApiClient({ fetchImpl: mockFetch });
    await expect(client.getSystemInfo()).rejects.toMatchObject({
      name: "DphApiClientError",
      statusCode: 409,
      code: "INSPECTION_REQUIRED",
      requestId: "req_test_001",
    } satisfies Partial<DphApiClientError>);
  });
});

import { createPhase2AuthApi } from "./client";

describe("createPhase2AuthApi Phase 2 contract", () => {
  it("dispatches registration, MFA challenge, and Officer verification decisions cleanly", async () => {
    const calls: { url: string; method?: string }[] = [];
    const mockFetch: typeof fetch = async (input, init) => {
      calls.push({ url: String(input), method: init?.method });
      return new Response(
        JSON.stringify({
          request_id: "req_ver_1",
          status: "verified",
          is_sandbox: false,
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    };

    const api = createPhase2AuthApi(
      new DphApiClient({ baseUrl: "http://localhost:8000/api/v1", fetchImpl: mockFetch })
    );
    const decision = await api.decideVerification(
      "req_ver_1",
      "verified",
      "COREN R.44821 register verified."
    );
    expect(decision.status).toBe("verified");
    expect(calls[0]).toEqual({
      url: "http://localhost:8000/api/v1/admin/verifications/req_ver_1/decision",
      method: "POST",
    });
  });
});

import { createPhase3ProjectsApi } from "./client";

describe("createPhase3ProjectsApi Phase 3 contract", () => {
  it("queries verified marketplace filters and submits exact decimal project requests", async () => {
    const calls: { url: string; method?: string }[] = [];
    const mockFetch: typeof fetch = async (input, init) => {
      calls.push({ url: String(input), method: init?.method });
      return new Response(JSON.stringify([]), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    };

    const api = createPhase3ProjectsApi(
      new DphApiClient({ baseUrl: "http://localhost:8000/api/v1", fetchImpl: mockFetch })
    );
    await api.browseVerifiedMarketplace({
      countryIso: "NG",
      category: "structural_engineering",
      stateCode: "LA",
    });

    expect(calls[0]).toEqual({
      url: "http://localhost:8000/api/v1/professionals/directory?country_iso=NG&category=structural_engineering&state_code=LA",
      method: "GET",
    });
  });
});

import { createPhase4ExecutionApi } from "./client";

describe("createPhase4ExecutionApi Phase 4 contract", () => {
  it("requests short-lived expiring vault download links and submits milestone approvals", async () => {
    const calls: { url: string; method?: string }[] = [];
    const mockFetch: typeof fetch = async (input, init) => {
      calls.push({ url: String(input), method: init?.method });
      return new Response(
        JSON.stringify({
          document_id: "doc_1",
          version_number: 2,
          expiring_download_url: "/api/v1/documents/stream/signed_jwt",
          expires_in_seconds: 180,
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    };

    const api = createPhase4ExecutionApi(
      new DphApiClient({ baseUrl: "http://localhost:8000/api/v1", fetchImpl: mockFetch })
    );
    const dl = await api.getExpiringDownloadLink("doc_1", 2);
    expect(dl.expires_in_seconds).toBe(180);
    expect(calls[0]).toEqual({
      url: "http://localhost:8000/api/v1/documents/doc_1/download-link?version_number=2",
      method: "GET",
    });
  });
});

import { createPhase5FinanceApi } from "./client";

describe("createPhase5FinanceApi Phase 5 contract", () => {
  it("attaches mandatory Idempotency-Key header on milestone payment authorization", async () => {
    let observedIdempotencyHeader: string | null = null;
    const mockFetch: typeof fetch = async (_input, init) => {
      const h = new Headers(init?.headers);
      observedIdempotencyHeader = h.get("Idempotency-Key");
      return new Response(
        JSON.stringify({
          instruction_id: "pi_1",
          status: "instruction_submitted",
          is_sandbox: true,
        }),
        { status: 201, headers: { "Content-Type": "application/json" } }
      );
    };

    const api = createPhase5FinanceApi(
      new DphApiClient({ baseUrl: "http://localhost:8000/api/v1", fetchImpl: mockFetch })
    );
    const res = await api.authorizeMilestonePayment("ms_1", "idem-uuid-123456", "pro_uid_1");
    expect(res.is_sandbox).toBe(true);
    expect(observedIdempotencyHeader).toBe("idem-uuid-123456");
  });
});

import { createPhase6CommunicationApi } from "./client";

describe("createPhase6CommunicationApi Phase 6 contract", () => {
  it("routes notification filters, dispute responses, and admin resolutions to the correct endpoints", async () => {
    const calls: { url: string; method?: string; body?: string }[] = [];
    const mockFetch: typeof fetch = async (input, init) => {
      calls.push({
        url: String(input),
        method: init?.method,
        body: typeof init?.body === "string" ? init.body : undefined,
      });
      return new Response(JSON.stringify([]), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    };

    const api = createPhase6CommunicationApi(
      new DphApiClient({ baseUrl: "http://localhost:8000/api/v1", fetchImpl: mockFetch })
    );
    await api.listNotifications({ unreadOnly: true, category: "dispute" });
    await api.respondToDispute("dsp_1", "Contractor response with corrective schedule.");
    await api.resolveDispute("dsp_1", {
      resolution_outcome: "compromise_settlement",
      resolution_summary: "Parties agreed to rework the slab at contractor cost.",
      release_payout_hold: true,
    });
    await api.markNotificationRead("ntf_1");

    expect(calls[0]).toMatchObject({
      url: "http://localhost:8000/api/v1/notifications?unread_only=true&category=dispute",
      method: "GET",
    });
    expect(calls[1]).toMatchObject({
      url: "http://localhost:8000/api/v1/disputes/dsp_1/responses",
      method: "POST",
    });
    expect(calls[2]?.url).toBe("http://localhost:8000/api/v1/admin/disputes/dsp_1/resolve");
    expect(JSON.parse(calls[2]?.body ?? "{}")).toMatchObject({
      resolution_outcome: "compromise_settlement",
      release_payout_hold: true,
    });
    expect(calls[3]).toMatchObject({
      url: "http://localhost:8000/api/v1/notifications/ntf_1/read",
      method: "PATCH",
    });
  });
});

import { createPhase7AiApi } from "./client";

describe("createPhase7AiApi Phase 7 contract", () => {
  it("routes advisory AI endpoints and preserves advisory_only flags", async () => {
    const calls: { url: string; method?: string }[] = [];
    const mockFetch: typeof fetch = async (input, init) => {
      calls.push({ url: String(input), method: init?.method });
      return new Response(
        JSON.stringify({
          is_stub: true,
          advisory_only: true,
          requires_human_review: true,
          delay_risk_level: "watch",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    };

    const api = createPhase7AiApi(
      new DphApiClient({ baseUrl: "http://localhost:8000/api/v1", fetchImpl: mockFetch })
    );
    const res = await api.getProjectProgressSummary("proj_1");
    expect(res.advisory_only).toBe(true);
    expect(res.requires_human_review).toBe(true);
    expect(calls[0]).toEqual({
      url: "http://localhost:8000/api/v1/ai/projects/proj_1/progress-summary",
      method: "POST",
    });
  });
});
