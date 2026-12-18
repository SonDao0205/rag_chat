import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { loadFixture } from "../../../app/testing/contracts";
import { mockFetchWithFixtures, type MockFetch } from "../../../app/testing/mockFetch";
import { ADMIN_SESSION } from "../../../app/testing/sessionFixtures";
import { setSession } from "../../../auth/session";
import { DocumentsPage } from "../DocumentsPage";

type Route = { contract: string; name: string };

let mock: MockFetch | null = null;

function mockPage(overrides: Record<string, Route> = {}): MockFetch {
  mock = mockFetchWithFixtures({
    "GET /documents": { contract: "documents.list", name: "success" },
    "GET /document-groups": { contract: "document_groups.list", name: "success" },
    "GET /admin/stats": { contract: "admin.stats", name: "success" },
    ...overrides,
  });
  return mock;
}

function renderPage() {
  return render(
    <MemoryRouter initialEntries={["/admin/documents"]}>
      <DocumentsPage pollIntervalMs={15} />
    </MemoryRouter>,
  );
}

// Cho GET job trả lần lượt các fixture đã chọn (lần cuối lặp lại), còn lại chuyển cho mock gốc.
function sequenceJob(jobId: string, names: string[]): { polls: () => number } {
  const base = mock;
  if (base === null) {
    throw new Error("Gọi mockPage trước.");
  }
  let polled = 0;
  const wrapped: typeof fetch = async (input, init) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    const path = new URL(url, "http://fixture.local").pathname;
    if ((init?.method ?? "GET").toUpperCase() === "GET" && path === "/documents/jobs/" + jobId) {
      const name = names[Math.min(polled, names.length - 1)] ?? "ready";
      polled += 1;
      const fixture = loadFixture("documents.job_status", name);
      base.calls.push({ url, init });
      return new Response(JSON.stringify(fixture.body), {
        status: fixture.status,
        headers: { "Content-Type": "application/json" },
      });
    }
    return base.fetch(input, init);
  };
  globalThis.fetch = wrapped;
  return { polls: () => polled };
}

function callsTo(method: string, path: string) {
  return (mock?.calls ?? []).filter(
    (call) => (call.init?.method ?? "GET").toUpperCase() === method && new URL(call.url, "http://x.local").pathname === path,
  );
}

function fillUploadForm(file: File) {
  fireEvent.change(screen.getByLabelText("Tệp tài liệu"), { target: { files: [file] } });
  fireEvent.change(screen.getByLabelText("Đơn vị ban hành"), { target: { value: "Phòng Đào tạo" } });
  fireEvent.change(screen.getByLabelText(/^Mã tài liệu/), { target: { value: "doc_example_01" } });
  fireEvent.change(screen.getByLabelText("Phiên bản"), { target: { value: "2026.1" } });
  fireEvent.change(screen.getByLabelText("Ngày hiệu lực"), { target: { value: "2026-09-01" } });
}

async function openUploadModal() {
  await screen.findByText("Quy chế đào tạo mẫu");
  fireEvent.click(screen.getByRole("button", { name: /Thêm tài liệu/ }));
  return screen.findByRole("dialog", { name: "Thêm tài liệu" });
}

beforeEach(() => {
  setSession(ADMIN_SESSION);
});

afterEach(() => {
  mock?.restore();
  mock = null;
  setSession(null);
});

describe("Kho tài liệu", () => {
  it("hiển thị tài liệu với nhóm, quyền đọc, phạm vi khóa, hiệu lực và AI Context", async () => {
    mockPage();
    renderPage();

    expect(await screen.findByText("Quy chế đào tạo mẫu")).toBeTruthy();
    const table = screen.getByRole("table");
    expect(within(table).getByText("Quy chế và nội quy")).toBeTruthy();
    expect(within(table).getByText("Sinh viên, Giảng viên và Quản trị viên")).toBeTruthy();
    expect(within(table).getByText("Giảng viên và Quản trị viên")).toBeTruthy();
    expect(within(table).getByText("01/09/2026 → 31/08/2027")).toBeTruthy();
    expect(within(table).getByText("K2022, K2023")).toBeTruthy();
    expect(within(table).getByText("Đang bật")).toBeTruthy();
    expect(within(table).getByText("Nhóm đang tắt")).toBeTruthy();
    expect(within(table).getByText("Sẵn sàng")).toBeTruthy();
    expect(within(table).getByText("Lỗi nạp")).toBeTruthy();
    const link = within(table).getByRole("link", { name: "Mở tệp Quy chế đào tạo mẫu" });
    expect(link.getAttribute("href")).toContain("/uploads/quy-che-dao-tao-mau.pdf");
    expect(link.getAttribute("target")).toBe("_blank");
    expect(screen.getByText("2 tài liệu")).toBeTruthy();
  });

  it("hiển thị thống kê từ admin.stats", async () => {
    mockPage();
    renderPage();

    const stats = await screen.findByRole("region", { name: "Thống kê kho tài liệu" });
    await waitFor(() => expect(within(stats).getByText("38 PDF · 3 DOCX · 1 TXT")).toBeTruthy());
    expect(within(stats).getByText("42")).toBeTruthy();
    expect(within(stats).getByText("36 / 42")).toBeTruthy();
    expect(within(stats).getByText("95% đã lập chỉ mục")).toBeTruthy();
    expect(within(stats).getByText("34")).toBeTruthy();
  });

  it("lọc danh sách theo tên tệp hoặc nhóm", async () => {
    mockPage();
    renderPage();
    await screen.findByText("Quy chế đào tạo mẫu");

    fireEvent.change(screen.getByPlaceholderText("Tìm tên tệp hoặc nhóm..."), { target: { value: "giáo viên" } });

    expect(screen.queryByText("Quy chế đào tạo mẫu")).toBeNull();
    expect(screen.getByText("Quy chế nội bộ dành cho cán bộ")).toBeTruthy();
  });

  it("báo lỗi tải danh sách bằng thông báo tiếng Việt", async () => {
    mockPage({ "GET /documents": { contract: "documents.list", name: "forbidden" } });
    renderPage();

    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("không có quyền");
  });
});

describe("Tải tài liệu lên", () => {
  it("chặn tệp trên 30 MB ngay ở trình duyệt và không gọi POST", async () => {
    mockPage();
    renderPage();
    const dialog = await openUploadModal();

    const big = new File(["x"], "lon.pdf", { type: "application/pdf" });
    Object.defineProperty(big, "size", { value: 30 * 1024 * 1024 + 1 });
    fireEvent.change(screen.getByLabelText("Tệp tài liệu"), { target: { files: [big] } });

    expect((await within(dialog).findByRole("alert")).textContent).toContain("30 MB");
    fireEvent.click(within(dialog).getByRole("button", { name: "Tải lên & Lập chỉ mục" }));
    expect(callsTo("POST", "/documents")).toHaveLength(0);
  });

  it("202: đóng modal, hiện vị trí hàng chờ rồi theo dõi tới khi sẵn sàng", async () => {
    mockPage({ "POST /documents": { contract: "documents.upload", name: "accepted" } });
    const seq = sequenceJob("job_example_01", ["queued", "processing", "ready"]);
    renderPage();
    await openUploadModal();

    fillUploadForm(new File(["%PDF"], "quy-che.pdf", { type: "application/pdf" }));
    fireEvent.click(screen.getByRole("button", { name: "Tải lên & Lập chỉ mục" }));

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect((await screen.findByRole("status")).textContent).toContain("Vị trí trong hàng chờ: 1");

    const post = callsTo("POST", "/documents")[0];
    expect(post).toBeDefined();
    const body = post?.init?.body;
    expect(body).toBeInstanceOf(FormData);
    const form = body as FormData;
    expect(form.get("doc_id")).toBe("doc_example_01");
    expect(form.get("version")).toBe("2026.1");
    expect(form.get("access_role")).toBe("student");
    expect(form.get("context_enabled")).toBe("true");
    expect(form.get("cohorts")).toBe("[]");
    expect(form.get("effective_date")).toBe("2026-09-01");
    expect(form.has("expires_on")).toBe(false);
    expect((form.get("file") as File).name).toBe("quy-che.pdf");

    await waitFor(() => expect(screen.getByRole("status").textContent).toContain("đã lập chỉ mục xong"));
    expect(seq.polls()).toBeGreaterThanOrEqual(3);
    const polledAfter = seq.polls();
    await new Promise((resolve) => setTimeout(resolve, 80));
    expect(seq.polls()).toBe(polledAfter);
  });

  it("tác vụ thất bại hiện lý do từ máy chủ", async () => {
    mockPage({ "POST /documents": { contract: "documents.upload", name: "accepted" } });
    sequenceJob("job_example_01", ["failed"]);
    renderPage();
    await openUploadModal();

    fillUploadForm(new File(["%PDF"], "scan.pdf", { type: "application/pdf" }));
    fireEvent.click(screen.getByRole("button", { name: "Tải lên & Lập chỉ mục" }));

    await waitFor(() => expect(screen.getByRole("status").textContent).toContain("Tệp không có văn bản đọc được."));
  });

  it("200 already_ready: báo nội dung đã nạp, không theo dõi tác vụ", async () => {
    mockPage({ "POST /documents": { contract: "documents.upload", name: "already_ready" } });
    renderPage();
    await openUploadModal();

    fillUploadForm(new File(["%PDF"], "quy-che.pdf", { type: "application/pdf" }));
    fireEvent.click(screen.getByRole("button", { name: "Tải lên & Lập chỉ mục" }));

    expect((await screen.findByRole("status")).textContent).toContain("đã được nạp trước đó");
    await new Promise((resolve) => setTimeout(resolve, 60));
    expect(callsTo("GET", "/documents/jobs/job_example_01")).toHaveLength(0);
  });

  it.each([
    ["version_conflict", "đã tồn tại với nội dung tệp khác"],
    ["file_too_large", "30 MB"],
    ["unsupported_media_type", "PDF có lớp văn bản"],
    ["invalid_input", "Tệp hỏng"],
  ])("lỗi %s hiện thông báo và giữ modal mở", async (name, expected) => {
    mockPage({ "POST /documents": { contract: "documents.upload", name } });
    renderPage();
    const dialog = await openUploadModal();

    fillUploadForm(new File(["%PDF"], "quy-che.pdf", { type: "application/pdf" }));
    fireEvent.click(screen.getByRole("button", { name: "Tải lên & Lập chỉ mục" }));

    const alert = await within(dialog).findByRole("alert");
    expect(alert.textContent).toContain(expected);
    expect(screen.getByRole("dialog", { name: "Thêm tài liệu" })).toBeTruthy();
  });
});

describe("Sửa tài liệu", () => {
  it("gửi PATCH cho tài liệu và cho phiên bản hiện hành", async () => {
    mockPage({
      "PATCH /documents/doc_example_01": { contract: "documents.update", name: "updated" },
      "PATCH /documents/doc_example_01/versions/2026.1": { contract: "documents.version_update", name: "updated" },
    });
    renderPage();
    await screen.findByText("Quy chế đào tạo mẫu");

    fireEvent.click(screen.getByRole("button", { name: "Sửa tài liệu Quy chế đào tạo mẫu" }));
    const dialog = await screen.findByRole("dialog", { name: "Sửa thông tin tài liệu" });
    fireEvent.click(within(dialog).getByLabelText("Cho phép dùng làm AI Context"));
    fireEvent.change(within(dialog).getByLabelText("Khóa tuyển sinh áp dụng", { exact: false }), {
      target: { value: "K2022, K2023" },
    });
    fireEvent.click(within(dialog).getByRole("button", { name: "Cập nhật" }));

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    const docPatch = callsTo("PATCH", "/documents/doc_example_01")[0];
    expect(JSON.parse(String(docPatch?.init?.body))).toEqual({
      group_id: "grp_example_01",
      access_role: "student",
      context_enabled: false,
    });
    const versionPatch = callsTo("PATCH", "/documents/doc_example_01/versions/2026.1")[0];
    expect(JSON.parse(String(versionPatch?.init?.body))).toEqual({
      title: "Quy chế đào tạo mẫu",
      cohorts: ["K2022", "K2023"],
      effective_date: "2026-09-01",
      expires_on: "2027-08-31",
    });
  });

  it("effective_date_conflict hiện thông báo và giữ modal", async () => {
    mockPage({
      "PATCH /documents/doc_example_01/versions/2026.1": { contract: "documents.version_update", name: "effective_date_conflict" },
    });
    renderPage();
    await screen.findByText("Quy chế đào tạo mẫu");

    fireEvent.click(screen.getByRole("button", { name: "Sửa tài liệu Quy chế đào tạo mẫu" }));
    const dialog = await screen.findByRole("dialog", { name: "Sửa thông tin tài liệu" });
    fireEvent.change(within(dialog).getByLabelText("Ngày hiệu lực"), { target: { value: "2026-10-01" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Cập nhật" }));

    expect((await within(dialog).findByRole("alert")).textContent).toContain("bắt đầu cùng ngày");
    expect(callsTo("PATCH", "/documents/doc_example_01")).toHaveLength(0);
  });
});

describe("Xóa tài liệu", () => {
  it("cảnh báo không thể hoàn tác rồi gọi DELETE", async () => {
    mockPage({ "DELETE /documents/doc_example_01": { contract: "documents.delete", name: "deleted" } });
    renderPage();
    await screen.findByText("Quy chế đào tạo mẫu");

    fireEvent.click(screen.getByRole("button", { name: "Xóa tài liệu Quy chế đào tạo mẫu" }));
    const dialog = await screen.findByRole("dialog", { name: "Xác nhận xóa tài liệu" });
    expect(dialog.textContent).toContain("không thể hoàn tác");
    fireEvent.click(within(dialog).getByRole("button", { name: "Xóa tài liệu" }));

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(callsTo("DELETE", "/documents/doc_example_01")).toHaveLength(1);
    expect(screen.getByRole("status").textContent).toContain("Đã xóa tài liệu");
  });

  it("document_busy giữ modal và báo tài liệu đang có tác vụ nạp", async () => {
    mockPage({ "DELETE /documents/doc_example_01": { contract: "documents.delete", name: "document_busy" } });
    renderPage();
    await screen.findByText("Quy chế đào tạo mẫu");

    fireEvent.click(screen.getByRole("button", { name: "Xóa tài liệu Quy chế đào tạo mẫu" }));
    const dialog = await screen.findByRole("dialog", { name: "Xác nhận xóa tài liệu" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Xóa tài liệu" }));

    expect((await within(dialog).findByRole("alert")).textContent).toContain("đang có tác vụ nạp");
    expect(screen.getByRole("dialog", { name: "Xác nhận xóa tài liệu" })).toBeTruthy();
  });
});

describe("Phạm vi AI Context", () => {
  async function openContext() {
    await screen.findByText("Quy chế đào tạo mẫu");
    fireEvent.click(screen.getByRole("button", { name: /Phạm vi AI Context/ }));
    return screen.findByRole("dialog", { name: "Phạm vi tài liệu AI Context" });
  }

  it("liệt kê nhóm kèm trạng thái bật tắt và bật nhóm bằng PATCH", async () => {
    mockPage({ "PATCH /document-groups/grp_example_02": { contract: "document_groups.update", name: "updated" } });
    renderPage();
    const dialog = await openContext();

    const on = within(dialog).getByLabelText("Bật AI Context cho nhóm Quy chế và nội quy") as HTMLInputElement;
    const off = within(dialog).getByLabelText("Bật AI Context cho nhóm Tài liệu nội bộ giáo viên") as HTMLInputElement;
    expect(on.checked).toBe(true);
    expect(off.checked).toBe(false);

    fireEvent.click(off);
    await waitFor(() => expect(callsTo("PATCH", "/document-groups/grp_example_02")).toHaveLength(1));
    expect(JSON.parse(String(callsTo("PATCH", "/document-groups/grp_example_02")[0]?.init?.body))).toEqual({
      context_enabled: true,
    });
  });

  it("thêm nhóm mới", async () => {
    mockPage({ "POST /document-groups": { contract: "document_groups.create", name: "created" } });
    renderPage();
    const dialog = await openContext();

    fireEvent.change(within(dialog).getByLabelText("Tên nhóm mới cần thêm"), { target: { value: "Thông báo" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Thêm nhóm" }));

    await waitFor(() => expect(callsTo("POST", "/document-groups")).toHaveLength(1));
    expect(JSON.parse(String(callsTo("POST", "/document-groups")[0]?.init?.body))).toEqual({
      name: "Thông báo",
      context_enabled: true,
    });
  });

  it("group_exists khi thêm trùng tên", async () => {
    mockPage({ "POST /document-groups": { contract: "document_groups.create", name: "group_exists" } });
    renderPage();
    const dialog = await openContext();

    fireEvent.change(within(dialog).getByLabelText("Tên nhóm mới cần thêm"), { target: { value: "Quy chế và nội quy" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Thêm nhóm" }));

    expect((await within(dialog).findByRole("alert")).textContent).toContain("Tên nhóm đã tồn tại");
  });

  it("đổi tên nhóm bằng PATCH", async () => {
    mockPage({ "PATCH /document-groups/grp_example_01": { contract: "document_groups.update", name: "updated" } });
    renderPage();
    const dialog = await openContext();

    fireEvent.click(within(dialog).getByRole("button", { name: "Đổi tên nhóm Quy chế và nội quy" }));
    fireEvent.change(within(dialog).getByLabelText("Tên nhóm mới"), { target: { value: "Quy chế mới" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Lưu tên" }));

    await waitFor(() => expect(callsTo("PATCH", "/document-groups/grp_example_01")).toHaveLength(1));
    expect(JSON.parse(String(callsTo("PATCH", "/document-groups/grp_example_01")[0]?.init?.body))).toEqual({
      name: "Quy chế mới",
    });
  });

  it("xóa nhóm và báo group_not_empty khi nhóm còn tài liệu", async () => {
    mockPage({
      "DELETE /document-groups/grp_example_01": { contract: "document_groups.delete", name: "group_not_empty" },
      "DELETE /document-groups/grp_example_02": { contract: "document_groups.delete", name: "deleted" },
    });
    renderPage();
    const dialog = await openContext();

    fireEvent.click(within(dialog).getByRole("button", { name: "Xóa nhóm Quy chế và nội quy" }));
    expect((await within(dialog).findByRole("alert")).textContent).toContain("còn tài liệu");
    expect(within(dialog).getByText("Quy chế và nội quy")).toBeTruthy();

    fireEvent.click(within(dialog).getByRole("button", { name: "Xóa nhóm Tài liệu nội bộ giáo viên" }));
    // Fixture GET /document-groups luôn trả đủ nhóm nên chỉ kiểm lệnh DELETE và không còn lỗi.
    await waitFor(() => expect(callsTo("DELETE", "/document-groups/grp_example_02")).toHaveLength(1));
    await waitFor(() => expect(within(dialog).queryByRole("alert")).toBeNull());
  });
});

describe("Lịch sử phiên bản", () => {
  it("liệt kê phiên bản với hiệu lực, phạm vi khóa và liên kết tệp", async () => {
    mockPage({ "GET /documents/doc_example_01/versions": { contract: "documents.versions_list", name: "success" } });
    renderPage();
    await screen.findByText("Quy chế đào tạo mẫu");

    fireEvent.click(screen.getByRole("button", { name: "Lịch sử phiên bản Quy chế đào tạo mẫu" }));
    const dialog = await screen.findByRole("dialog", { name: "Lịch sử phiên bản" });
    const list = await within(dialog).findByRole("list", { name: "Các phiên bản" });

    expect(within(list).getAllByRole("listitem").length).toBeGreaterThanOrEqual(2);
    expect(within(list).getByText("Phiên bản 2025.3")).toBeTruthy();
    expect(within(list).getAllByText("Không truy xuất").length).toBeGreaterThanOrEqual(1);
    expect(within(list).getByText("Phạm vi khóa: K2021")).toBeTruthy();
    const link = within(list).getByRole("link", { name: "Mở tệp phiên bản 2025.3" });
    expect(link.getAttribute("href")).toContain("/uploads/");
  });
});
