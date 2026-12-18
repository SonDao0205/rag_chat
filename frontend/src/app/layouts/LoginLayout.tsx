import { Outlet } from "react-router";

// Khung đăng nhập chuyển tiếp. Màn đăng nhập và đổi mật khẩu tự dựng khung
// hai cột theo design/login.html trong AuthShell, nên layout này không thêm
// <main> lồng nhau.
export function LoginLayout() {
  return <Outlet />;
}
