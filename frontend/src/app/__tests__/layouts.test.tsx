import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { setSession } from "../../auth/session";
import { App } from "../App";
import { ADMIN_SESSION, STUDENT_SESSION } from "../testing/sessionFixtures";

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
}

beforeEach(() => {
  setSession(null);
});

afterEach(() => {
  setSession(null);
});

describe("Ba khung bố cục theo route", () => {
  it("render khung đăng nhập tại /login", () => {
    renderAt("/login");
    expect(screen.getByRole("heading", { name: "Đăng nhập tài khoản" })).toBeTruthy();
    expect(screen.getByLabelText("Email")).toBeTruthy();
  });

  it("render khung quản trị với điều hướng người dùng và tài liệu", () => {
    setSession(ADMIN_SESSION);
    renderAt("/admin/users");
    const nav = screen.getByRole("navigation", { name: "Điều hướng quản trị" });
    expect(nav).toBeTruthy();
    expect(screen.getByRole("link", { name: /Người dùng/ })).toBeTruthy();
    expect(screen.getByRole("link", { name: /Tài liệu/ })).toBeTruthy();
    expect(screen.getByRole("main", { name: "Quản trị" })).toBeTruthy();
  });

  it("render khung hỏi đáp tại /chat", () => {
    setSession(STUDENT_SESSION);
    renderAt("/chat");
    expect(screen.getByRole("main", { name: "Hỏi đáp" })).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Cổng hỏi đáp" })).toBeTruthy();
  });

  it("route lạ chuyển về /login", () => {
    renderAt("/khong-ton-tai");
    expect(screen.getByRole("heading", { name: "Đăng nhập tài khoản" })).toBeTruthy();
  });
});
