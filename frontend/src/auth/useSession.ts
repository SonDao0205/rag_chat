import { useSyncExternalStore } from "react";
import { getSession, subscribeSession, type AuthSession } from "./session";

// Đọc phiên hiện tại và tự cập nhật khi đăng nhập, đổi mật khẩu hoặc đăng xuất.
export function useSession(): AuthSession | null {
  return useSyncExternalStore(subscribeSession, getSession, getSession);
}
