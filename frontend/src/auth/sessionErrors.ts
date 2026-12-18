import { ApiError } from "../app/api/errors";

export type SessionFailure = { kind: "unauthenticated" } | { kind: "must_change_password" };

// Lỗi phiên cần điều hướng: 401 unauthenticated về đăng nhập, 403
// password_change_required sang màn đổi mật khẩu (G4).
export function readSessionFailure(error: unknown): SessionFailure | null {
  if (!(error instanceof ApiError)) {
    return null;
  }
  if (error.code === "unauthenticated" || error.status === 401) {
    return { kind: "unauthenticated" };
  }
  if (error.code === "password_change_required") {
    return { kind: "must_change_password" };
  }
  return null;
}
