import { afterEach, describe, expect, it } from "vitest";
import { request } from "../api/client";
import { ApiError } from "../api/errors";
import { getContract, loadExample, loadFixture } from "../testing/contracts";
import { mockFetchWithFixtures, type MockFetch } from "../testing/mockFetch";

// Fixture lấy từ contracts/ ở gốc repo (P0-C) qua alias @contracts.

let mock: MockFetch | null = null;

afterEach(() => {
  mock?.restore();
  mock = null;
});

describe("nạp fixture hợp đồng", () => {
  it("loadFixture lấy response theo contract và name", () => {
    const fixture = loadFixture("auth.login", "success");
    expect(fixture.status).toBe(200);
    expect(fixture.body).toMatchObject({ role: "student", token_type: "Bearer", is_change_pass: true });
  });

  it("loadExample lấy giá trị từ hợp đồng internal", () => {
    expect(loadExample("chat.internal.planner_output", "multi_intent_plan")).toMatchObject({
      classification: "multi_intent",
      plan_valid: true,
    });
  });

  it("báo lỗi khi thiếu contract hoặc name", () => {
    expect(() => getContract("auth.khong-co")).toThrow("Không tìm thấy hợp đồng");
    expect(() => loadFixture("auth.login", "khong-co")).toThrow("không có response");
    expect(() => loadFixture("chat.internal.planner_output", "multi_intent_plan")).toThrow("internal");
    expect(() => loadExample("auth.login", "success")).toThrow("http");
  });
});

describe("mock fetch dùng fixture", () => {
  it("client request nhận response từ fixture", async () => {
    mock = mockFetchWithFixtures({
      "POST /auth/login": { contract: "auth.login", name: "success" },
    });
    const result = await request<{ access_token: string }>("/auth/login", {
      method: "POST",
      body: { email: "sinhvien.mau@example.com", password: "MatKhauMau#01" },
    });
    expect(result.access_token).toBe("<jwt>");
    expect(mock.calls[0]?.url).toBe("http://localhost:8000/auth/login");
  });

  it("fixture lỗi đi qua chuẩn hóa ApiError, giữ Retry-After", async () => {
    mock = mockFetchWithFixtures({
      "POST /auth/login": { contract: "auth.login", name: "rate_limited" },
    });
    try {
      await request("/auth/login", { method: "POST", body: {} });
      throw new Error("request phải ném lỗi");
    } catch (error) {
      expect(error).toBeInstanceOf(ApiError);
      const apiError = error as ApiError;
      expect(apiError.status).toBe(429);
      expect(apiError.code).toBe("rate_limited");
      expect(apiError.retryAfterSeconds).toBe(60);
      expect(apiError.request_id).toBe("req_example");
    }
  });

  it("restore trả lại fetch gốc", () => {
    const before = globalThis.fetch;
    const localMock = mockFetchWithFixtures({});
    expect(globalThis.fetch).not.toBe(before);
    localMock.restore();
    expect(globalThis.fetch).toBe(before);
  });
});
