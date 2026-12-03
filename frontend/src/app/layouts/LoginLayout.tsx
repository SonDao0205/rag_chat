import { Outlet } from "react-router";

// Khung đăng nhập. P1 gắn màn hình đăng nhập và đặt lại mật khẩu vào Outlet.
export function LoginLayout() {
  return (
    <div className="login-layout">
      <main aria-label="Đăng nhập">
        <h1>RAG PTIT</h1>
        <Outlet />
      </main>
    </div>
  );
}
