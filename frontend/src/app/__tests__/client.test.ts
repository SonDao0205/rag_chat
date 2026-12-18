import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { request, resolveFileUrl } from "../api/client";
import { ApiError } from "../api/errors";
import { setAuthTokenProvider } from "../api/token";

const ORIGIN = "http://localhost:8000";

function jsonResponse(status: number, body: unknown, headers: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });
}

function stubFetch(impl: (url: string, init?: RequestInit) => Promise<Response>) {
  const calls: Array<{ url: string; init?: RequestInit }> = [];
  vi.stubGlobal("fetch", async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    calls.push({ url, init });
    return impl(url, init);
  });
  return calls;
}

beforeEach(() => {
  setAuthTokenProvider(() => null);
});

afterEach(() => {
  vi.unstubAllGlobals();
  setAuthTokenProvider(() => null);
});

describe("request ghép origin và header", () => {
  it("ghép path với VITE_API_ORIGIN", async () => {
    const calls = stubFetch(async () => jsonResponse(200, { ok: true }));
    const result = await request<{ ok: boolean }>("/users");
    expect(result.ok).toBe(true);
    expect(calls[0]?.url).toBe(ORIGIN + "/users");
  });

  it("gắn Authorization khi provider có token", async () => {
    setAuthTokenProvider(() => "token-thu-nghiem");
    const calls = stubFetch(async () => jsonResponse(200, {}));
    await request("/users");
    const headers = new Headers(calls[0]?.init?.headers);
    expect(headers.get("Authorization")).toBe("Bearer token-thu-nghiem");
  });

  it("không gắn Authorization khi chưa có token", async () => {
    const calls = stubFetch(async () => jsonResponse(200, {}));
    await request("/users");
    const headers = new Headers(calls[0]?.init?.headers);
    expect(headers.has("Authorization")).toBe(false);
  });

  it("gửi body JSON với Content-Type application/json", async () => {
    const calls = stubFetch(async () => jsonResponse(200, {}));
    await request("/auth/login", { method: "POST", body: { email: "sinhvien.mau@example.com" } });
    const headers = new Headers(calls[0]?.init?.headers);
    expect(headers.get("Content-Type")).toBe("application/json");
    expect(calls[0]?.init?.body).toBe(JSON.stringify({ email: "sinhvien.mau@example.com" }));
  });

  it("trả undefined cho 204", async () => {
    stubFetch(async () => new Response(null, { status: 204 }));
    const result = await request("/auth/logout", { method: "POST" });
    expect(result).toBeUndefined();
  });
});

describe("chuẩn hóa lỗi thành ApiError", () => {
  async function expectApiError(impl: () => Promise<Response>): Promise<ApiError> {
    stubFetch(impl);
    try {
      await request("/chat", { method: "POST", body: { question: "test" } });
      throw new Error("request phải ném lỗi");
    } catch (error) {
      expect(error).toBeInstanceOf(ApiError);
      return error as ApiError;
    }
  }

  it("429 kèm Retry-After thành retryAfterSeconds", async () => {
    const error = await expectApiError(async () =>
      jsonResponse(429, { code: "rate_limited", message: "Chậm lại.", request_id: "req_1" }, { "Retry-After": "45" }),
    );
    expect(error.status).toBe(429);
    expect(error.code).toBe("rate_limited");
    expect(error.request_id).toBe("req_1");
    expect(error.retryAfterSeconds).toBe(45);
    expect(error.kind).toBe("http");
  });

  it("429 không có Retry-After để retryAfterSeconds null", async () => {
    const error = await expectApiError(async () => jsonResponse(429, { code: "rate_limited", message: "Chậm lại.", request_id: "req_2" }));
    expect(error.retryAfterSeconds).toBeNull();
  });

  it("503 service_unavailable", async () => {
    const error = await expectApiError(async () =>
      jsonResponse(503, { code: "service_unavailable", message: "Dịch vụ không khả dụng.", request_id: "req_3" }),
    );
    expect(error.status).toBe(503);
    expect(error.code).toBe("service_unavailable");
  });

  it("504 deadline_exceeded", async () => {
    const error = await expectApiError(async () =>
      jsonResponse(504, { code: "deadline_exceeded", message: "Hết ngân sách thời gian.", request_id: "req_4" }),
    );
    expect(error.status).toBe(504);
    expect(error.code).toBe("deadline_exceeded");
  });

  it("phân biệt các mã 401 403 404 409 413 415 422 khi body thiếu code", async () => {
    const expected: Array<[number, string]> = [
      [401, "unauthenticated"],
      [403, "forbidden"],
      [404, "not_found"],
      [409, "conflict"],
      [413, "file_too_large"],
      [415, "unsupported_media_type"],
      [422, "invalid_input"],
    ];
    for (const [status, code] of expected) {
      vi.unstubAllGlobals();
      const error = await expectApiError(async () => jsonResponse(status, { message: "lỗi" }));
      expect(error.status).toBe(status);
      expect(error.code).toBe(code);
      expect(error.request_id).toBeNull();
    }
  });

  it("body lỗi không phải JSON thành kind invalid_body nhưng giữ status", async () => {
    const error = await expectApiError(async () => new Response("<html>Bad Gateway</html>", { status: 503 }));
    expect(error.kind).toBe("invalid_body");
    expect(error.status).toBe(503);
    expect(error.code).toBe("service_unavailable");
  });

  it("lỗi mạng thành kind network, status null", async () => {
    stubFetch(async () => {
      throw new TypeError("Failed to fetch");
    });
    try {
      await request("/users");
      throw new Error("request phải ném lỗi");
    } catch (error) {
      expect(error).toBeInstanceOf(ApiError);
      const apiError = error as ApiError;
      expect(apiError.kind).toBe("network");
      expect(apiError.status).toBeNull();
      expect(apiError.code).toBe("network_error");
    }
  });

  it("body thành công không phải JSON thành kind invalid_body", async () => {
    const error = await expectApiError(async () => new Response("không phải json", { status: 200 }));
    expect(error.kind).toBe("invalid_body");
    expect(error.status).toBe(200);
    expect(error.code).toBe("invalid_body");
  });
});

describe("resolveFileUrl", () => {
  it("ghép đường dẫn tương đối với origin backend", () => {
    expect(resolveFileUrl("/uploads/tailieu.pdf")).toBe(ORIGIN + "/uploads/tailieu.pdf");
  });

  it("thêm dấu gạch khi path thiếu", () => {
    expect(resolveFileUrl("uploads/tailieu.pdf")).toBe(ORIGIN + "/uploads/tailieu.pdf");
  });
});
