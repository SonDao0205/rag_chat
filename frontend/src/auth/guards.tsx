import type { ReactNode } from "react";
import { Navigate } from "react-router";
import { landingPathFor, type Role } from "./session";
import { useSession } from "./useSession";

// Chặn màn hình cần đăng nhập. Tài khoản chưa đổi mật khẩu tạm luôn bị đưa
// tới màn đổi mật khẩu theo G4.
export function RequireAuth({ children }: { children: ReactNode }) {
  const session = useSession();
  if (session === null) {
    return <Navigate to="/login" replace />;
  }
  if (!session.is_change_pass) {
    return <Navigate to="/change-password" replace />;
  }
  return <>{children}</>;
}

export function LandingRedirect() {
  const session = useSession();
  if (session === null) {
    return <Navigate to="/login" replace />;
  }
  if (!session.is_change_pass) {
    return <Navigate to="/change-password" replace />;
  }
  return <Navigate to={landingPathFor(session.role)} replace />;
}

// Kiểm tra role phía client chỉ để điều hướng. Backend vẫn quyết định quyền.
export function RequireRole({ role, children }: { role: Role; children: ReactNode }) {
  const session = useSession();
  if (session === null) {
    return <Navigate to="/login" replace />;
  }
  if (!session.is_change_pass) {
    return <Navigate to="/change-password" replace />;
  }
  if (session.role !== role) {
    return <Navigate to={landingPathFor(session.role)} replace />;
  }
  return <>{children}</>;
}
