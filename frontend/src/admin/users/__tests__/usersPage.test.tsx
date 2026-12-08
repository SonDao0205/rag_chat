import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { App } from "../../../app/App";
import { mockFetchWithFixtures, type MockFetch } from "../../../app/testing/mockFetch";
import { ADMIN_SESSION } from "../../../app/testing/sessionFixtures";
import { getSession, setSession } from "../../../auth/session";

let mock: MockFetch | null = null;

function renderAdminPage() {
  return render(
    <MemoryRouter initialEntries={["/admin/users"]}>
      <App />
    </MemoryRouter>,
  );
}

// Mặc định nạp danh sách và thống kê; ca riêng ghi đè route cần kiểm tra lỗi.
function mockPage(overrides: Record<string, { contract: string; name: string }> = {}) {
  mock = mockFetchWithFixtures({
    "GET /users": { contract: "auth.users_list", name: "success" },
    "GET /admin/stats": { contract: "admin.stats", name: "success" },
    ...overrides,
  });
  return mock;
}

beforeEach(() => {
  setSession(ADMIN_SESSION);
});

afterEach(() => {
  mock?.restore();
  mock = null;
  setSession(null);
});

describe("Danh sách tài khoản", () => {
  it("hiển thị tài khoản, nhãn vai trò và phạm vi tài liệu theo role", async () => {
    mockPage();
    renderAdminPage();

    expect(await screen.findByText("sinhvien.mau@example.com")).toBeTruthy();
    const table = screen.getByRole("table");
    expect(within(table).getByText("Sinh viên")).toBeTruthy();
    expect(within(table).getByText("Giảng viên")).toBeTruthy();
    expect(within(table).getByText("Quản trị viên")).toBeTruthy();
    expect(within(table).getByText("Tài liệu dành cho Sinh viên")).toBeTruthy();
    expect(within(table).getByText("Tài liệu Sinh viên và Giảng viên")).toBeTruthy();
    expect(within(table).getByText("Toàn bộ kho tài liệu")).toBeTruthy();
    expect(within(table).getByText("Đã khóa")).toBeTruthy();
    expect(screen.getByText("3 tài khoản")).toBeTruthy();
  });

  it("hiển thị số liệu thống kê từ admin.stats", async () => {
    mockPage();
    renderAdminPage();

    const stats = await screen.findByRole("region", { name: "Thống kê tài khoản" });
    expect(within(stats).getByText("324")).toBeTruthy();
    expect(within(stats).getByText("280")).toBeTruthy();
    expect(within(stats).getByText("40")).toBeTruthy();
    expect(within(stats).getByText("4")).toBeTruthy();
    expect(within(stats).getByText("318 hoạt động · 6 đã khóa")).toBeTruthy();
  });

  it("lỗi thống kê chỉ ảnh hưởng thẻ số liệu", async () => {
    mockPage({ "GET /admin/stats": { contract: "admin.stats", name: "forbidden" } });
    renderAdminPage();

    // Bốn thẻ cùng báo lỗi, danh sách vẫn hiển thị bình thường.
    expect((await screen.findAllByText("Không tải được số liệu thống kê.")).length).toBe(4);
    expect(await screen.findByText("sinhvien.mau@example.com")).toBeTruthy();
  });

  it("lọc danh sách theo tên hoặc email phía client", async () => {
    mockPage();
    renderAdminPage();
    await screen.findByText("sinhvien.mau@example.com");

    fireEvent.change(screen.getByLabelText(/Tìm tài khoản/), { target: { value: "giangvien" } });

    const table = screen.getByRole("table");
    expect(within(table).getByText("giangvien.mau@example.com")).toBeTruthy();
    expect(within(table).queryByText("sinhvien.mau@example.com")).toBeNull();

    fireEvent.change(screen.getByLabelText(/Tìm tài khoản/), { target: { value: "khong-co-ai" } });
    expect(screen.getByText("Không có tài khoản nào khớp bộ lọc hiện tại.")).toBeTruthy();
  });

  it("không cho tự khóa tài khoản đang đăng nhập", async () => {
    mockPage();
    renderAdminPage();
    await screen.findByText("quantri.mau@example.com");

    // Tài khoản quản trị mẫu đang bị khóa nên nút của chính mình là mở khóa.
    const selfLock = screen.getByRole("button", { name: "Mở khóa tài khoản Lê Văn Mẫu" }) as HTMLButtonElement;
    expect(selfLock.disabled).toBe(true);
    const otherLock = screen.getByRole("button", { name: "Khóa tài khoản Nguyễn Văn Mẫu" }) as HTMLButtonElement;
    expect(otherLock.disabled).toBe(false);
  });
});

describe("Cấp tài khoản", () => {
  it("tạo xong thêm vào danh sách và nhắc đổi mật khẩu", async () => {
    mockPage({ "POST /users": { contract: "auth.users_create", name: "created" } });
    renderAdminPage();
    await screen.findByText("sinhvien.mau@example.com");

    fireEvent.click(screen.getByRole("button", { name: "Cấp tài khoản" }));
    const dialog = screen.getByRole("dialog", { name: "Cấp tài khoản mới" });
    fireEvent.change(within(dialog).getByLabelText("Họ và tên"), { target: { value: "Phạm Văn Mẫu" } });
    fireEvent.change(within(dialog).getByLabelText("Email"), { target: { value: "SV.Moi@Example.com" } });
    fireEvent.change(within(dialog).getByLabelText("Khóa tuyển sinh"), { target: { value: "K2023" } });
    fireEvent.change(within(dialog).getByLabelText("Mật khẩu tạm thời"), { target: { value: "MatKhauTamMau#01" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Cấp tài khoản" }));

    expect(await screen.findByText(/Đã cấp tài khoản cho sv.moi@example.com/)).toBeTruthy();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByText("4 tài khoản")).toBeTruthy();

    const call = mock?.calls.find((item) => item.url.endsWith("/users") && item.init?.method === "POST");
    const body = JSON.parse(String(call?.init?.body)) as Record<string, unknown>;
    expect(body).toMatchObject({ email: "sv.moi@example.com", cohort: "K2023", role: "student" });
  });

  it("email trùng hiển thị lỗi và giữ modal mở", async () => {
    mockPage({ "POST /users": { contract: "auth.users_create", name: "email_exists" } });
    renderAdminPage();
    await screen.findByText("sinhvien.mau@example.com");

    fireEvent.click(screen.getByRole("button", { name: "Cấp tài khoản" }));
    const dialog = screen.getByRole("dialog", { name: "Cấp tài khoản mới" });
    fireEvent.change(within(dialog).getByLabelText("Họ và tên"), { target: { value: "Phạm Văn Mẫu" } });
    fireEvent.change(within(dialog).getByLabelText("Email"), { target: { value: "sinhvien.mau@example.com" } });
    fireEvent.change(within(dialog).getByLabelText("Mật khẩu tạm thời"), { target: { value: "MatKhauTamMau#01" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Cấp tài khoản" }));

    expect((await within(dialog).findByRole("alert")).textContent).toContain("Email đã được dùng");
    expect(screen.getByRole("dialog", { name: "Cấp tài khoản mới" })).toBeTruthy();
  });
});

describe("Khóa và đặt lại mật khẩu", () => {
  it("khóa tài khoản báo số phiên đã thu hồi", async () => {
    mockPage({ "PATCH /users/usr_example_01": { contract: "auth.users_update", name: "locked" } });
    renderAdminPage();
    await screen.findByText("sinhvien.mau@example.com");

    fireEvent.click(screen.getByRole("button", { name: "Khóa tài khoản Nguyễn Văn Mẫu" }));
    const dialog = screen.getByRole("dialog", { name: "Xác nhận khóa tài khoản" });
    expect(within(dialog).getByText(/sẽ bị thu hồi/)).toBeTruthy();
    fireEvent.click(within(dialog).getByRole("button", { name: "Khóa tài khoản" }));

    expect(await screen.findByText("Đã khóa tài khoản và thu hồi 2 phiên đang mở.")).toBeTruthy();
  });

  it("hiển thị mật khẩu tạm đúng một lần sau khi đặt lại", async () => {
    mockPage({ "POST /users/usr_example_02/password-reset": { contract: "auth.users_password_reset", name: "success" } });
    renderAdminPage();
    await screen.findByText("giangvien.mau@example.com");

    fireEvent.click(screen.getByRole("button", { name: "Đặt lại mật khẩu Trần Thị Mẫu" }));
    const form = screen.getByRole("dialog", { name: "Đặt lại mật khẩu tạm" });
    fireEvent.change(within(form).getByLabelText("Mật khẩu tạm mới"), { target: { value: "MatKhauTamMoi#02" } });
    fireEvent.click(within(form).getByRole("button", { name: "Đặt lại mật khẩu" }));

    const issued = await screen.findByRole("dialog", { name: "Đã đặt lại mật khẩu tạm" });
    expect(within(issued).getByText("MatKhauTamMoi#02")).toBeTruthy();
    expect(within(issued).getByText(/thu hồi 2 phiên/)).toBeTruthy();
    fireEvent.click(within(issued).getByRole("button", { name: "Đã ghi nhận" }));

    await waitFor(() => {
      expect(screen.queryByText("MatKhauTamMoi#02")).toBeNull();
    });
  });

  it("sửa vai trò gửi PATCH và cập nhật bảng", async () => {
    mockPage({ "PATCH /users/usr_example_01": { contract: "auth.users_update", name: "unlocked" } });
    renderAdminPage();
    await screen.findByText("sinhvien.mau@example.com");

    fireEvent.click(screen.getByRole("button", { name: "Sửa tài khoản Nguyễn Văn Mẫu" }));
    const dialog = screen.getByRole("dialog", { name: "Sửa thông tin tài khoản" });
    fireEvent.change(within(dialog).getByLabelText("Khóa tuyển sinh"), { target: { value: "K2024" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Cập nhật" }));

    expect(await screen.findByText("Đã cập nhật tài khoản.")).toBeTruthy();
    const call = mock?.calls.find((item) => item.init?.method === "PATCH");
    expect(call?.url).toBe("http://localhost:8000/users/usr_example_01");
    expect(JSON.parse(String(call?.init?.body))).toEqual({ cohort: "K2024" });
  });
});

describe("Nhập theo lô", () => {
  it("báo kết quả theo từng dòng và mật khẩu tạm của dòng tạo mới", async () => {
    mockPage({ "POST /users/import": { contract: "auth.users_import", name: "imported" } });
    renderAdminPage();
    await screen.findByText("sinhvien.mau@example.com");

    fireEvent.click(screen.getByRole("button", { name: "Nhập theo lô" }));
    const dialog = screen.getByRole("dialog", { name: "Nhập tài khoản theo lô" });
    const file = new File(["Ho va ten,Email\nPham Van Mau,sv.moi.01@example.com"], "danh-sach.csv", {
      type: "text/csv",
    });
    fireEvent.change(within(dialog).getByLabelText("Tệp CSV"), { target: { files: [file] } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Nhập từ tệp" }));

    expect(await within(dialog).findByText("Tổng 3 dòng: 1 tạo mới, 1 trùng, 1 lỗi.")).toBeTruthy();
    expect(within(dialog).getByText("TamMau01#k")).toBeTruthy();
    expect(within(dialog).getByText("Tài khoản đã tồn tại.")).toBeTruthy();
    expect(within(dialog).getByText("Thiếu email.")).toBeTruthy();
  });
});

describe("Phiên hết hạn trong trang quản trị", () => {
  it("401 khi tải danh sách đưa về màn đăng nhập và xoá phiên", async () => {
    mockPage({ "GET /users": { contract: "auth.users_list", name: "unauthenticated" } });
    renderAdminPage();

    expect(await screen.findByRole("heading", { name: "Đăng nhập tài khoản" })).toBeTruthy();
    expect(getSession()).toBeNull();
  });

  it("403 password_change_required chuyển sang màn đổi mật khẩu", async () => {
    mockPage({ "GET /users": { contract: "auth.users_list", name: "password_change_required" } });
    renderAdminPage();

    expect(await screen.findByRole("heading", { name: "Đổi mật khẩu" })).toBeTruthy();
  });
});
