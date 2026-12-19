import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { loadFixture } from "../../app/testing/contracts";
import { ChatLayout } from "../../app/layouts/ChatLayout";
import { sessionFor } from "../../app/testing/sessionFixtures";
import { setSession } from "../../auth/session";
import { ChatPage } from "../ChatPage";

type Fixture = { contract: string; name: string };
type Literal = { status: number; headers?: Record<string, string>; body: unknown };
type Step = Fixture | Literal | "blob";

interface Call {
  method: string;
  path: string;
  search: string;
  body: unknown;
}

const originalFetch = globalThis.fetch;
let calls: Call[] = [];

// Mỗi route "METHOD /path" nhận một danh sách phản hồi dùng lần lượt (lần cuối lặp lại).
function script(routes: Record<string, Step[]>) {
  calls = [];
  const cursor = new Map<string, number>();
  globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    const parsed = new URL(url, "http://fixture.local");
    const method = (init?.method ?? "GET").toUpperCase();
    const key = method + " " + parsed.pathname;
    calls.push({
      method,
      path: parsed.pathname,
      search: parsed.search,
      body: typeof init?.body === "string" ? JSON.parse(init.body) : null,
    });
    const steps = routes[key];
    if (steps === undefined || steps.length === 0) {
      return new Response(JSON.stringify({ code: "not_found", message: "Chưa khai báo " + key, request_id: "fx" }), {
        status: 404,
        headers: { "Content-Type": "application/json" },
      });
    }
    const index = Math.min(cursor.get(key) ?? 0, steps.length - 1);
    cursor.set(key, index + 1);
    const step = steps[index] as Step;
    if (step === "blob") {
      return new Response(new Blob(["%PDF"], { type: "application/pdf" }), { status: 200 });
    }
    const fixture = "contract" in step ? loadFixture(step.contract, step.name) : step;
    const body = fixture.status === 204 || fixture.body === null ? null : JSON.stringify(fixture.body);
    return new Response(body, { status: fixture.status, headers: { "Content-Type": "application/json", ...fixture.headers } });
  }) as typeof fetch;
}

function callsTo(method: string, path: string): Call[] {
  return calls.filter((call) => call.method === method && call.path === path);
}

const LIST_OK: Step = { contract: "chat.sessions_list", name: "success" };

function renderChat(role: "student" | "lecturer" | "admin" = "student") {
  setSession(sessionFor(role));
  return render(
    <MemoryRouter initialEntries={["/chat"]}>
      <Routes>
        <Route path="/chat" element={<ChatLayout />}>
          <Route index element={<ChatPage />} />
        </Route>
        <Route path="/login" element={<p>Trang đăng nhập</p>} />
        <Route path="/change-password" element={<p>Trang đổi mật khẩu</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

async function ask(text: string) {
  const box = screen.getByLabelText("Câu hỏi của bạn");
  fireEvent.change(box, { target: { value: text } });
  fireEvent.click(screen.getByRole("button", { name: "Gửi câu hỏi" }));
}

beforeEach(() => {
  setSession(null);
});

afterEach(() => {
  globalThis.fetch = originalFetch;
  setSession(null);
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe("Gửi câu hỏi", () => {
  it("hiện câu trả lời kèm nguồn, nhắc đối chiếu và không có câu hỏi gợi ý hay 'Nguồn AI'", async () => {
    script({ "GET /chat/sessions": [LIST_OK], "POST /chat": [{ contract: "chat.post", name: "answered" }] });
    renderChat();
    expect(screen.queryByText(/Nguồn AI/)).toBeNull();
    expect(screen.queryByText(/Câu hỏi gợi ý|Gợi ý câu hỏi/i)).toBeNull();
    await ask("Điều kiện tốt nghiệp là gì?");

    expect(await screen.findByText(/Sinh viên cần tích lũy đủ tín chỉ/)).toBeTruthy();
    expect(callsTo("POST", "/chat")[0]?.body).toEqual({ question: "Điều kiện tốt nghiệp là gì?", session_id: null });
    expect(screen.getByText("Nguồn trích dẫn:")).toBeTruthy();
    expect(screen.getByText(/\[1\] Quy chế đào tạo mẫu/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Nguồn 1" })).toBeTruthy();
    expect(screen.getByText(/đối chiếu với nguồn trích dẫn/)).toBeTruthy();
    // Danh sách phiên được tải lại sau khi gửi.
    await waitFor(() => expect(callsTo("GET", "/chat/sessions").length).toBe(2));
  });

  it("Enter gửi, Shift+Enter không gửi, nút bị khóa khi đang chờ", async () => {
    let release: () => void = () => undefined;
    const gate = new Promise<void>((resolve) => {
      release = resolve;
    });
    script({ "GET /chat/sessions": [LIST_OK], "POST /chat": [{ contract: "chat.post", name: "answered" }] });
    const inner = globalThis.fetch;
    globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
      if ((init?.method ?? "GET") === "POST") {
        await gate;
      }
      return inner(input, init);
    }) as typeof fetch;
    renderChat();
    const box = screen.getByLabelText("Câu hỏi của bạn");
    fireEvent.change(box, { target: { value: "Xin chào" } });
    fireEvent.keyDown(box, { key: "Enter", shiftKey: true });
    expect(callsTo("POST", "/chat").length).toBe(0);
    fireEvent.keyDown(box, { key: "Enter" });
    await waitFor(() => expect(screen.getByText(/Đang tra cứu tài liệu/)).toBeTruthy());
    expect((screen.getByRole("button", { name: "Gửi câu hỏi" }) as HTMLButtonElement).disabled).toBe(true);
    release();
    await screen.findByText(/Sinh viên cần tích lũy đủ tín chỉ/);
    expect(callsTo("POST", "/chat").length).toBe(1);
  });

  it("hỏi làm rõ rồi bổ sung, kể cả lần làm rõ thứ hai", async () => {
    script({
      "GET /chat/sessions": [LIST_OK],
      "POST /chat": [
        { contract: "chat.post", name: "clarification_required" },
        { contract: "chat.continue", name: "clarification_required_again" },
        { contract: "chat.continue", name: "answered" },
      ],
    });
    renderChat();
    await ask("Điều kiện tốt nghiệp?");
    expect(await screen.findByText(/cho biết đang áp dụng quy chế cho khóa nào/)).toBeTruthy();

    await ask("Khóa 2022");
    expect(await screen.findByText(/hệ đào tạo chính quy hay văn bằng hai/)).toBeTruthy();
    expect(callsTo("POST", "/chat")[1]?.body).toEqual({
      clarification_id: "cl_example",
      supplement: "Khóa 2022",
      session_id: "ses_example_01",
    });

    await ask("Chính quy");
    expect(await screen.findByText(/Với khóa 2022, sinh viên cần tích lũy/)).toBeTruthy();
    expect(callsTo("POST", "/chat")[2]?.body).toMatchObject({ clarification_id: "cl_example_02", supplement: "Chính quy" });
  });

  it("câu hỏi bị từ chối hiện thành bong bóng trợ lý", async () => {
    script({ "GET /chat/sessions": [LIST_OK], "POST /chat": [{ contract: "chat.post", name: "refused" }] });
    renderChat();
    await ask("Thời tiết hôm nay?");
    expect(await screen.findByText("Câu hỏi nằm ngoài phạm vi tài liệu đã duyệt.")).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("yêu cầu làm rõ hết hạn: báo lỗi và lần sau hỏi lại như câu hỏi mới", async () => {
    script({
      "GET /chat/sessions": [LIST_OK],
      "POST /chat": [
        { contract: "chat.post", name: "clarification_required" },
        { contract: "chat.continue", name: "clarification_not_found" },
        { contract: "chat.post", name: "answered" },
      ],
    });
    renderChat();
    await ask("Điều kiện tốt nghiệp?");
    await screen.findByText(/cho biết đang áp dụng quy chế/);
    await ask("Khóa 2022");
    expect(await screen.findByText(/Yêu cầu làm rõ đã hết hạn/)).toBeTruthy();
    await ask("Điều kiện tốt nghiệp khóa 2022 là gì?");
    await screen.findByText(/Sinh viên cần tích lũy đủ tín chỉ/);
    expect(callsTo("POST", "/chat")[2]?.body).toEqual({
      question: "Điều kiện tốt nghiệp khóa 2022 là gì?",
      session_id: "ses_example_01",
    });
  });

  it("session_not_found: báo lỗi và lần sau mở phiên mới", async () => {
    script({
      "GET /chat/sessions": [LIST_OK],
      "GET /chat/sessions/ses_example_01": [{ contract: "chat.sessions_get", name: "success" }],
      "POST /chat": [{ contract: "chat.post", name: "session_not_found" }, { contract: "chat.post", name: "answered" }],
    });
    renderChat();
    fireEvent.click(await screen.findByRole("button", { name: /Quy chế tốt nghiệp khóa 2022/ }));
    await screen.findByText("Điều kiện tốt nghiệp của khóa 2022 là gì?");
    await ask("Câu hỏi tiếp");
    expect(await screen.findByText(/Phiên hỏi đáp này không còn tồn tại/)).toBeTruthy();
    await ask("Hỏi lại");
    await screen.findAllByText(/Sinh viên cần tích lũy đủ tín chỉ/);
    expect(callsTo("POST", "/chat")[0]?.body).toMatchObject({ session_id: "ses_example_01" });
    expect(callsTo("POST", "/chat")[1]?.body).toMatchObject({ session_id: null });
  });

  it("429 có Retry-After: hiện số giây và khóa nút gửi lẫn nút Thử lại", async () => {
    script({ "GET /chat/sessions": [LIST_OK], "POST /chat": [{ contract: "chat.post", name: "rate_limited" }] });
    renderChat();
    await ask("Câu hỏi");
    expect(await screen.findByText(/thử lại sau 120 giây/)).toBeTruthy();
    expect((screen.getByRole("button", { name: "Gửi câu hỏi" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("Câu hỏi của bạn"), { target: { value: "Câu khác" } });
    expect((screen.getByRole("button", { name: "Gửi câu hỏi" }) as HTMLButtonElement).disabled).toBe(true);
    expect((screen.getByRole("button", { name: "Thử lại" }) as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByText(/Có thể gửi lại sau 120 giây/)).toBeTruthy();
  });

  it.each([
    ["503", "service_unavailable", /Hệ thống đang bận/],
    ["504", "deadline_exceeded", /phản hồi quá lâu/],
  ])("%s: giữ yêu cầu và gửi lại được bằng nút Thử lại", async (_label, name, pattern) => {
    script({
      "GET /chat/sessions": [LIST_OK],
      "POST /chat": [{ contract: "chat.post", name }, { contract: "chat.post", name: "answered" }],
    });
    renderChat();
    await ask("Điều kiện tốt nghiệp?");
    expect(await screen.findByText(pattern)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Thử lại" }));
    expect(await screen.findByText(/Sinh viên cần tích lũy đủ tín chỉ/)).toBeTruthy();
    expect(screen.queryByText(pattern)).toBeNull();
    expect(callsTo("POST", "/chat").map((call) => call.body)).toEqual([
      { question: "Điều kiện tốt nghiệp?", session_id: null },
      { question: "Điều kiện tốt nghiệp?", session_id: null },
    ]);
  });

  it("401 xóa phiên và chuyển về đăng nhập; 403 password_change_required sang đổi mật khẩu", async () => {
    script({ "GET /chat/sessions": [LIST_OK], "POST /chat": [{ contract: "chat.post", name: "unauthenticated" }] });
    renderChat();
    await ask("Câu hỏi");
    expect(await screen.findByText("Trang đăng nhập")).toBeTruthy();

    script({ "GET /chat/sessions": [LIST_OK], "POST /chat": [{ contract: "chat.post", name: "password_change_required" }] });
    renderChat();
    await ask("Câu hỏi");
    expect(await screen.findByText("Trang đổi mật khẩu")).toBeTruthy();
  });
});

describe("Đánh giá câu trả lời", () => {
  async function answered() {
    renderChat();
    await ask("Điều kiện tốt nghiệp?");
    await screen.findByText(/Sinh viên cần tích lũy đủ tín chỉ/);
  }

  it("gửi đánh giá rồi đổi ý", async () => {
    script({
      "GET /chat/sessions": [LIST_OK],
      "POST /chat": [{ contract: "chat.post", name: "answered" }],
      "PUT /chat/answers/ans_example_01/feedback": [{ contract: "chat.feedback", name: "saved" }],
    });
    await answered();
    fireEvent.click(screen.getByRole("button", { name: "Hữu ích" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Hữu ích" }).getAttribute("aria-pressed")).toBe("true"));
    fireEvent.click(screen.getByRole("button", { name: "Chưa hữu ích" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Chưa hữu ích" }).getAttribute("aria-pressed")).toBe("true"));
    expect(screen.getByRole("button", { name: "Hữu ích" }).getAttribute("aria-pressed")).toBe("false");
    expect(callsTo("PUT", "/chat/answers/ans_example_01/feedback").map((call) => call.body)).toEqual([
      { rating: "helpful" },
      { rating: "not_helpful" },
    ]);
  });

  it("lỗi khi gửi đánh giá: báo lỗi và không đánh dấu đã chọn", async () => {
    script({
      "GET /chat/sessions": [LIST_OK],
      "POST /chat": [{ contract: "chat.post", name: "answered" }],
      "PUT /chat/answers/ans_example_01/feedback": [{ contract: "chat.feedback", name: "answer_not_found" }],
    });
    await answered();
    fireEvent.click(screen.getByRole("button", { name: "Hữu ích" }));
    expect(await screen.findByText("Không tìm thấy câu trả lời để đánh giá.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Hữu ích" }).getAttribute("aria-pressed")).toBe("false");
  });
});

describe("Nguồn trích dẫn", () => {
  it("liên kết nguồn nối file_url với origin backend", async () => {
    script({ "GET /chat/sessions": [LIST_OK], "POST /chat": [{ contract: "chat.post", name: "answered" }] });
    renderChat();
    await ask("Điều kiện tốt nghiệp?");
    const link = await screen.findByRole("link", { name: /\[1\] Quy chế đào tạo mẫu/ });
    expect(link.getAttribute("href")).toBe("http://localhost:8000/uploads/quy-che-dao-tao-mau.pdf");
  });

  it("nguồn mất quyền (không có file_url) hiện không có liên kết", async () => {
    const answered = loadFixture("chat.post", "answered").body as { citations: Array<Record<string, unknown>> };
    const { file_url: _omit, ...withoutUrl } = answered.citations[0] as Record<string, unknown>;
    void _omit;
    script({
      "GET /chat/sessions": [LIST_OK],
      "POST /chat": [{ status: 200, body: { ...answered, citations: [withoutUrl] } }],
    });
    renderChat();
    await ask("Điều kiện tốt nghiệp?");
    await screen.findByText(/\[1\] Quy chế đào tạo mẫu/);
    expect(screen.queryByRole("link", { name: /Quy chế đào tạo mẫu/ })).toBeNull();
    expect(screen.queryByRole("button", { name: "Nguồn 1" })).toBeNull();
  });

  it("mở tệp 404 hiện thông báo nhẹ, không mở tab trắng", async () => {
    script({
      "GET /chat/sessions": [LIST_OK],
      "POST /chat": [{ contract: "chat.post", name: "answered" }],
      "GET /uploads/quy-che-dao-tao-mau.pdf": [{ status: 404, body: { code: "not_found", message: "Không tìm thấy", request_id: "r" } }],
    });
    const open = vi.spyOn(window, "open").mockReturnValue(null);
    renderChat();
    await ask("Điều kiện tốt nghiệp?");
    fireEvent.click(await screen.findByRole("link", { name: /\[1\] Quy chế đào tạo mẫu/ }));
    expect(await screen.findByText(/đã bị xóa hoặc quyền truy cập của bạn đã thay đổi/)).toBeTruthy();
    expect(open).not.toHaveBeenCalled();
  });

  it("mở tệp thành công bằng blob ở tab mới", async () => {
    script({
      "GET /chat/sessions": [LIST_OK],
      "POST /chat": [{ contract: "chat.post", name: "answered" }],
      "GET /uploads/quy-che-dao-tao-mau.pdf": ["blob"],
    });
    const open = vi.spyOn(window, "open").mockReturnValue(null);
    URL.createObjectURL = vi.fn(() => "blob:fake");
    URL.revokeObjectURL = vi.fn();
    renderChat();
    await ask("Điều kiện tốt nghiệp?");
    fireEvent.click(await screen.findByRole("link", { name: /\[1\] Quy chế đào tạo mẫu/ }));
    await waitFor(() => expect(open).toHaveBeenCalledWith("blob:fake", "_blank", "noopener"));
  });
});

describe("Danh sách phiên", () => {
  it("nhóm theo ngày Việt Nam", async () => {
    const now = Date.now();
    const iso = (hoursAgo: number) => new Date(now - hoursAgo * 3_600_000).toISOString();
    const item = (id: string, title: string, hoursAgo: number) => ({
      session_id: id,
      title,
      message_count: 2,
      created_at: iso(hoursAgo),
      updated_at: iso(hoursAgo),
    });
    // Mốc 0 giờ trước luôn thuộc hôm nay; 30 giờ trước luôn thuộc hôm qua hoặc 2 ngày trước.
    script({
      "GET /chat/sessions": [
        {
          status: 200,
          body: {
            items: [item("a", "Phiên hôm nay", 0), item("b", "Phiên cũ hơn", 24 * 40), item("c", "Phiên tuần qua", 24 * 4)],
            total: 3,
            request_id: "r",
          },
        },
      ],
    });
    renderChat();
    const nav = await screen.findByRole("navigation", { name: "Lịch sử các phiên" });
    await within(nav).findByText("Phiên hôm nay");
    const labels = within(nav).getAllByRole("heading").map((heading) => heading.textContent);
    expect(labels).toEqual(["Hôm nay", "7 ngày qua", "Cũ hơn"]);
    expect(within(within(nav).getByRole("region", { name: "7 ngày qua" })).getByText("Phiên tuần qua")).toBeTruthy();
    expect(within(nav).getAllByText(/\d{2}:\d{2} · 2 tin nhắn/).length).toBe(3);
  });

  it("tìm kiếm có debounce, chỉ gọi một lần với q cuối cùng", async () => {
    script({ "GET /chat/sessions": [LIST_OK] });
    renderChat();
    await screen.findByText("Quy chế tốt nghiệp khóa 2022");
    expect(callsTo("GET", "/chat/sessions").length).toBe(1);
    const search = screen.getByLabelText("Tìm lịch sử phiên");
    fireEvent.change(search, { target: { value: "quy" } });
    fireEvent.change(search, { target: { value: "quy chế" } });
    expect(callsTo("GET", "/chat/sessions").length).toBe(1);
    await waitFor(() => expect(callsTo("GET", "/chat/sessions").length).toBe(2));
    expect(callsTo("GET", "/chat/sessions")[1]?.search).toBe("?q=" + encodeURIComponent("quy chế"));
    await new Promise((resolve) => setTimeout(resolve, 450));
    expect(callsTo("GET", "/chat/sessions").length).toBe(2);
  });

  it("kết quả tìm rỗng hiện thông báo", async () => {
    script({ "GET /chat/sessions": [LIST_OK, { contract: "chat.sessions_list", name: "empty_result" }] });
    renderChat();
    await screen.findByText("Quy chế tốt nghiệp khóa 2022");
    fireEvent.change(screen.getByLabelText("Tìm lịch sử phiên"), { target: { value: "không có" } });
    expect(await screen.findByText("Không có phiên nào khớp từ khóa.")).toBeTruthy();
  });

  it("503 khi tải danh sách hiện lỗi trong thanh bên và thử lại được", async () => {
    script({ "GET /chat/sessions": [{ contract: "chat.sessions_list", name: "service_unavailable" }, LIST_OK] });
    renderChat();
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toMatch(/hệ thống đang bận/);
    fireEvent.click(within(alert).getByRole("button", { name: "Thử lại" }));
    expect(await screen.findByText("Quy chế tốt nghiệp khóa 2022")).toBeTruthy();
  });

  it("chọn phiên tải lịch sử, đánh dấu phiên đang xem; phiên mới xóa luồng", async () => {
    script({
      "GET /chat/sessions": [LIST_OK],
      "GET /chat/sessions/ses_example_01": [{ contract: "chat.sessions_get", name: "success" }],
    });
    renderChat();
    const row = await screen.findByRole("button", { name: /Quy chế tốt nghiệp khóa 2022/ });
    fireEvent.click(row);
    expect(await screen.findByText("Điều kiện tốt nghiệp của khóa 2022 là gì?")).toBeTruthy();
    expect(screen.getByText("Tài liệu hiện có không nêu đủ căn cứ cho chuẩn ngoại ngữ theo khóa này.")).toBeTruthy();
    expect(screen.getByText(/\[1\] Quy chế đào tạo mẫu/)).toBeTruthy();
    expect(row.getAttribute("aria-current")).toBe("true");

    fireEvent.click(screen.getByRole("button", { name: /Phiên hỏi đáp mới/ }));
    await waitFor(() => expect(screen.queryByText("Điều kiện tốt nghiệp của khóa 2022 là gì?")).toBeNull());
    expect(row.getAttribute("aria-current")).toBeNull();
  });

  it("phiên không còn tồn tại khi mở lịch sử hiện thông báo trong luồng", async () => {
    script({
      "GET /chat/sessions": [LIST_OK],
      "GET /chat/sessions/ses_example_01": [{ contract: "chat.sessions_get", name: "session_not_found" }],
    });
    renderChat();
    fireEvent.click(await screen.findByRole("button", { name: /Quy chế tốt nghiệp khóa 2022/ }));
    expect(await screen.findByText("Phiên hỏi đáp này không còn tồn tại.")).toBeTruthy();
  });
});

describe("Khung hỏi đáp", () => {
  it("liên kết quản trị chỉ hiện với role admin", async () => {
    script({ "GET /chat/sessions": [LIST_OK] });
    const { unmount } = renderChat("student");
    await screen.findByText("Quy chế tốt nghiệp khóa 2022");
    expect(screen.queryByRole("link", { name: /Admin/ })).toBeNull();
    unmount();

    script({ "GET /chat/sessions": [LIST_OK] });
    const lecturer = renderChat("lecturer");
    await screen.findByText("Quy chế tốt nghiệp khóa 2022");
    expect(screen.queryByRole("link", { name: /Admin/ })).toBeNull();
    lecturer.unmount();

    script({ "GET /chat/sessions": [LIST_OK] });
    renderChat("admin");
    expect(await screen.findByRole("link", { name: /Admin/ })).toBeTruthy();
  });
});
