import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { setSession } from "../../auth/session";
import { App } from "../App";
import { registerFeature, resetFeatures } from "../features";
import { ADMIN_SESSION, STUDENT_SESSION } from "../testing/sessionFixtures";

beforeEach(() => {
  setSession(null);
});

afterEach(() => {
  resetFeatures();
  setSession(null);
});

describe("Đăng ký tính năng", () => {
  it("route và mục điều hướng đăng ký xuất hiện trong khung admin", () => {
    setSession(ADMIN_SESSION);
    registerFeature({
      id: "demo",
      adminRoutes: [{ path: "demo", element: <p>Nội dung demo</p> }],
      adminNav: [{ label: "Demo", to: "/admin/demo" }],
    });
    render(
      <MemoryRouter initialEntries={["/admin/demo"]}>
        <App />
      </MemoryRouter>,
    );
    expect(screen.getByRole("link", { name: /Demo/ })).toBeTruthy();
    expect(screen.getByText("Nội dung demo")).toBeTruthy();
  });

  it("route chat đăng ký render trong khung hỏi đáp", () => {
    setSession(STUDENT_SESSION);
    registerFeature({
      id: "chat-demo",
      chatRoutes: [{ path: "history", element: <p>Lịch sử chat</p> }],
    });
    render(
      <MemoryRouter initialEntries={["/chat/history"]}>
        <App />
      </MemoryRouter>,
    );
    expect(screen.getByRole("main", { name: "Hỏi đáp" })).toBeTruthy();
    expect(screen.getByText("Lịch sử chat")).toBeTruthy();
  });

  it("từ chối đăng ký trùng id", () => {
    registerFeature({ id: "trung" });
    expect(() => registerFeature({ id: "trung" })).toThrow("Tính năng đã đăng ký");
  });
});
