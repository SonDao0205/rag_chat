import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { App } from "../../app/App";
import { mockFetchWithFixtures, type MockFetch } from "../../app/testing/mockFetch";
import { ADMIN_SESSION, STUDENT_SESSION, sessionFor } from "../../app/testing/sessionFixtures";
import { getSession, setSession } from "../session";

let mock: MockFetch | null = null;

beforeEach(() => {
  setSession(null);
});

afterEach(() => {
  mock?.restore();
  mock = null;
  setSession(null);
});

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
}

function submitLogin(email: string, password: string) {
  fireEvent.change(screen.getByLabelText("Email"), { target: { value: email } });
  fireEvent.change(screen.getByLabelText("Mật khẩu"), { target: { value: password } });
  fireEvent.click(screen.getByRole("button", { name: "Đăng nhập vào hệ thống" }));
}

describe("Đăng nhập", () => {
  it("đăng nhập thành công bằng email và mở cổng hỏi đáp cho sinh viên", async () => {
    mock = mockFetchWithFixtures({ "POST /auth/login": { contract: "auth.login", name: "success" } });
    renderAt("/login");
    submitLogin("SinhVien.Mau@Example.com ", "MatKhauMau#01");

    expect(await screen.findByRole("main", { name: "Hỏi đáp" })).toBeTruthy();
    expect(getSession()?.role).toBe("student");
    expect(screen.getByText("Chế độ: Sinh viên")).toBeTruthy();

    const call = mock.calls[0];
    expect(call?.url).toBe("http://localhost:8000/auth/login");
    const body = JSON.parse(String(call?.init?.body)) as { email: string };
    expect(body.email).toBe("sinhvien.mau@example.com");
  });

  it("tài khoản có mật khẩu tạm bị đưa sang màn đổi mật khẩu", async () => {
    mock = mockFetchWithFixtures({
      "POST /auth/login": { contract: "auth.login", name: "success_temporary_password" },
    });
    renderAt("/login");
    submitLogin("giangvien.mau@example.com", "MatKhauTamMau#00");

    expect(await screen.findByRole("heading", { name: "Đổi mật khẩu" })).toBeTruthy();
    expect(screen.getByLabelText("Mật khẩu hiện tại")).toBeTruthy();
    expect(getSession()?.is_change_pass).toBe(false);
  });

  it("sai thông tin đăng nhập hiển thị lỗi chung", async () => {
    mock = mockFetchWithFixtures({ "POST /auth/login": { contract: "auth.login", name: "invalid_credentials" } });
    renderAt("/login");
    submitLogin("sinhvien.mau@example.com", "SaiMatKhau#01");

    expect((await screen.findByRole("alert")).textContent).toBe("Thông tin đăng nhập không đúng.");
    expect(getSession()).toBeNull();
  });

  it("quá nhiều lần thử hiển thị thời gian chờ từ Retry-After", async () => {
    mock = mockFetchWithFixtures({ "POST /auth/login": { contract: "auth.login", name: "rate_limited" } });
    renderAt("/login");
    submitLogin("sinhvien.mau@example.com", "MatKhauMau#01");

    expect((await screen.findByRole("alert")).textContent).toContain("60 giây");
  });

  it("không có nút duy trì đăng nhập hay câu hỏi gợi ý", () => {
    renderAt("/login");
    expect(screen.queryByLabelText(/duy trì đăng nhập/i)).toBeNull();
    expect(screen.queryByText(/gợi ý/i)).toBeNull();
  });
});

describe("Điều hướng theo phiên", () => {
  it("quản trị viên đã đổi mật khẩu vào thẳng trang tài khoản", () => {
    setSession(ADMIN_SESSION);
    renderAt("/");
    expect(screen.getByRole("heading", { name: "Tài khoản & Phân quyền" })).toBeTruthy();
  });

  it("sinh viên mở /admin bị chuyển về cổng hỏi đáp", () => {
    setSession(STUDENT_SESSION);
    renderAt("/admin/users");
    expect(screen.getByRole("main", { name: "Hỏi đáp" })).toBeTruthy();
    expect(screen.queryByRole("heading", { name: "Tài khoản & Phân quyền" })).toBeNull();
  });

  it("phiên chưa đổi mật khẩu tạm bị chặn khỏi cổng hỏi đáp", () => {
    setSession(sessionFor("student", false));
    renderAt("/chat");
    expect(screen.getByRole("heading", { name: "Đổi mật khẩu" })).toBeTruthy();
  });

  it("chưa đăng nhập thì route lạ quay về màn đăng nhập", () => {
    renderAt("/khong-ton-tai");
    expect(screen.getByRole("heading", { name: "Đăng nhập tài khoản" })).toBeTruthy();
  });
});

describe("Đổi mật khẩu", () => {
  function fillChangeForm(current: string, next: string, confirm: string) {
    fireEvent.change(screen.getByLabelText("Mật khẩu hiện tại"), { target: { value: current } });
    fireEvent.change(screen.getByLabelText("Mật khẩu mới"), { target: { value: next } });
    fireEvent.change(screen.getByLabelText("Xác nhận mật khẩu mới"), { target: { value: confirm } });
    fireEvent.click(screen.getByRole("button", { name: "Xác nhận đổi mật khẩu" }));
  }

  it("đổi thành công hiện trạng thái thành công, kết thúc phiên và mời đăng nhập lại", async () => {
    mock = mockFetchWithFixtures({
      "POST /auth/password/change": { contract: "auth.password_change", name: "success" },
    });
    setSession(sessionFor("student", false));
    renderAt("/change-password");
    fillChangeForm("MatKhauTamMau#00", "MatKhauMoiMau#02", "MatKhauMoiMau#02");

    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.getByRole("alert").textContent).toContain("thành công");
    expect(screen.getByRole("heading", { name: "Đổi mật khẩu" })).toBeTruthy();
    expect(getSession()).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Đăng nhập lại" }));
    expect(await screen.findByRole("heading", { name: "Đăng nhập tài khoản" })).toBeTruthy();
  });

  it("đổi xong rồi tải lại màn đổi mật khẩu thì quay về đăng nhập", () => {
    setSession(null);
    renderAt("/change-password");
    expect(screen.getByRole("heading", { name: "Đăng nhập tài khoản" })).toBeTruthy();
  });

  it("sai mật khẩu hiện tại giữ người dùng ở màn đổi mật khẩu", async () => {
    mock = mockFetchWithFixtures({
      "POST /auth/password/change": { contract: "auth.password_change", name: "invalid_current_password" },
    });
    setSession(sessionFor("student", false));
    renderAt("/change-password");
    fillChangeForm("SaiMatKhau#00", "MatKhauMoiMau#02", "MatKhauMoiMau#02");

    expect((await screen.findByRole("alert")).textContent).toBe("Mật khẩu hiện tại không đúng.");
    expect(getSession()).not.toBeNull();
  });

  it("mật khẩu xác nhận lệch không gọi backend", () => {
    mock = mockFetchWithFixtures({});
    setSession(sessionFor("student", false));
    renderAt("/change-password");
    fillChangeForm("MatKhauTamMau#00", "MatKhauMoiMau#02", "MatKhauKhac#03");

    expect(screen.getByRole("alert").textContent).toBe("Mật khẩu xác nhận không khớp.");
    expect(mock.calls.length).toBe(0);
  });
});

describe("Đăng xuất", () => {
  it("gọi backend rồi xoá phiên và về màn đăng nhập", async () => {
    mock = mockFetchWithFixtures({ "POST /auth/logout": { contract: "auth.logout", name: "success" } });
    setSession(STUDENT_SESSION);
    renderAt("/chat");
    fireEvent.click(screen.getByRole("button", { name: "Đăng xuất" }));

    expect(await screen.findByRole("heading", { name: "Đăng nhập tài khoản" })).toBeTruthy();
    expect(getSession()).toBeNull();
    // Thanh bên hỏi đáp tải danh sách phiên ngay khi mở /chat nên logout không còn là lệnh gọi đầu.
    expect(mock.calls.map((call) => call.url)).toContain("http://localhost:8000/auth/logout");
  });

  it("backend lỗi vẫn đăng xuất cục bộ", async () => {
    mock = mockFetchWithFixtures({
      "POST /auth/logout": { contract: "auth.logout", name: "unauthenticated" },
    });
    setSession(STUDENT_SESSION);
    renderAt("/chat");
    fireEvent.click(screen.getByRole("button", { name: "Đăng xuất" }));

    expect(await screen.findByRole("heading", { name: "Đăng nhập tài khoản" })).toBeTruthy();
    expect(getSession()).toBeNull();
  });
});
