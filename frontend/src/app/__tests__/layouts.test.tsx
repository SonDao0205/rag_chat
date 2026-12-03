import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import { App } from "../App";

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
}

describe("Ba khung bố cục theo route", () => {
  it("render khung đăng nhập tại /login", () => {
    renderAt("/login");
    expect(screen.getByRole("main", { name: "Đăng nhập" })).toBeTruthy();
    expect(screen.getByText("Màn hình đăng nhập sẽ được nhóm tính năng triển khai ở phase sau.")).toBeTruthy();
  });

  it("render khung quản trị tại /admin với điều hướng người dùng và tài liệu", () => {
    renderAt("/admin/users");
    const nav = screen.getByRole("navigation", { name: "Điều hướng quản trị" });
    expect(nav).toBeTruthy();
    expect(screen.getByRole("link", { name: "Người dùng" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Tài liệu" })).toBeTruthy();
    expect(screen.getByText("Quản lý người dùng sẽ được nhóm tính năng triển khai ở phase sau.")).toBeTruthy();
  });

  it("render khung hỏi đáp tại /chat", () => {
    renderAt("/chat");
    expect(screen.getByRole("main", { name: "Hỏi đáp" })).toBeTruthy();
    expect(screen.getByText("Màn hình hỏi đáp sẽ được nhóm tính năng triển khai ở phase sau.")).toBeTruthy();
  });

  it("route lạ chuyển về /login", () => {
    renderAt("/khong-ton-tai");
    expect(screen.getByRole("main", { name: "Đăng nhập" })).toBeTruthy();
  });
});
