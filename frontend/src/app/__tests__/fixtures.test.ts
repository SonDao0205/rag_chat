import { afterEach, describe, expect, it } from "vitest";
import { request } from "../api/client";
import { ApiError } from "../api/errors";
import { getContract, loadExample, loadFixture, registerContract } from "../testing/contracts";
import { mockFetchWithFixtures, type MockFetch } from "../testing/mockFetch";
import tempLoginFixture from "../testing/__fixtures__/auth.login.json";
import tempPlannerFixture from "../testing/__fixtures__/planner.draft.json";
import type { Contract } from "../testing/contracts";

// Fixture giả tạm trong frontend; người ghép thay bằng fixture thật từ contracts/.
registerContract(tempLoginFixture as Contract);
registerContract(tempPlannerFixture as Contract);

let mock: MockFetch | null = null;

afterEach(() => {
  mock?.restore();
  mock = null;
});

describe("nạp fixture hợp đồng", () => {
  it("loadFixture lấy response theo contract và name", () => {
    const fixture = loadFixture("auth.login", "success");
    expect(fixture.status).toBe(200);
    expect(fixture.body).toMatchObject({ role: "user" });
  });

  it("loadExample lấy giá trị từ hợp đồng internal", () => {
    expect(loadExample("chat.planner", "simple_plan")).toMatchObject({ top_k: 5 });
  });

  it("báo lỗi khi thiếu contract hoặc name", () => {
    expect(() => getContract("auth.khong-co")).toThrow("Không tìm thấy hợp đồng");
    expect(() => loadFixture("auth.login", "khong-co")).toThrow("không có response");
    expect(() => loadFixture("chat.planner", "simple_plan")).toThrow("internal");
    expect(() => loadExample("auth.login", "success")).toThrow("http");
  });
});

describe("mock fetch dùng fixture", () => {
  it("client request nhận response từ fixture", async () => {
    mock = mockFetchWithFixtures({
      "POST /auth/login": { contract: "auth.login", name: "success" },
    });
    const result = await request<{ token: string }>("/auth/login", {
      method: "POST",
      body: { username: "sv001", password: "mat-khau-gia" },
    });
    expect(result.token).toBe("jwt-gia");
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
      expect(apiError.retryAfterSeconds).toBe(30);
      expect(apiError.request_id).toBe("req_fx_429");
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
