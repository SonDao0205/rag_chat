import { getContract, type ContractResponse } from "./contracts";

export interface MockFetchCall {
  url: string;
  init?: RequestInit;
}

export interface MockFetch {
  fetch: typeof fetch;
  calls: MockFetchCall[];
  restore: () => void;
}

function responseFromFixture(fixture: ContractResponse): Response {
  // 204/304 không được mang body. Fixture của các phản hồi này đặt body null.
  const body = fixture.status === 204 || fixture.status === 304 || fixture.body === null
    ? null
    : JSON.stringify(fixture.body);
  return new Response(body, {
    status: fixture.status,
    headers: { "Content-Type": "application/json", ...fixture.headers },
  });
}

// Mock fetch toàn cục dùng fixture hợp đồng để test màn hình độc lập.
// routes ánh xạ "METHOD /path" hoặc "/path" tới {contract, name}.
// Route không khớp trả 404 để ca test phát hiện gọi thiếu khai báo.
export function mockFetchWithFixtures(
  routes: Record<string, { contract: string; name: string }>,
): MockFetch {
  const calls: MockFetchCall[] = [];
  const originalFetch = globalThis.fetch;

  const mocked: typeof fetch = async (input, init) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    calls.push({ url, init });
    const method = (init?.method ?? "GET").toUpperCase();
    const path = new URL(url, "http://fixture.local").pathname;
    const route = routes[method + " " + path] ?? routes[path];
    if (!route) {
      return new Response(JSON.stringify({ code: "not_found", message: "Fixture chưa khai báo cho " + method + " " + path, request_id: "fx_missing" }), {
        status: 404,
        headers: { "Content-Type": "application/json" },
      });
    }
    const contract = getContract(route.contract);
    if (contract.kind !== "http") {
      throw new Error("mockFetchWithFixtures cần hợp đồng http: " + route.contract);
    }
    const fixture = contract.responses.find((item) => item.name === route.name);
    if (!fixture) {
      throw new Error("Hợp đồng " + route.contract + " không có response: " + route.name);
    }
    return responseFromFixture(fixture);
  };

  globalThis.fetch = mocked;
  return {
    fetch: mocked,
    calls,
    restore: () => {
      globalThis.fetch = originalFetch;
    },
  };
}
