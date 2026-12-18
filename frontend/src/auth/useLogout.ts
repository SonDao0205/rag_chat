import { useCallback, useState } from "react";
import { useNavigate } from "react-router";
import { logout } from "./api";
import { setSession } from "./session";

// Đăng xuất dùng chung cho thanh bên quản trị và cổng hỏi đáp. Phiên cục bộ
// luôn bị xoá kể cả khi backend không phản hồi, theo P1-C.1.
export function useLogout(): { pending: boolean; signOut: () => Promise<void> } {
  const navigate = useNavigate();
  const [pending, setPending] = useState(false);

  const signOut = useCallback(async () => {
    setPending(true);
    try {
      await logout();
    } catch {
      // Không chặn đăng xuất cục bộ khi backend lỗi hoặc phiên đã hết hạn.
    } finally {
      setSession(null);
      setPending(false);
      navigate("/login", { replace: true });
    }
  }, [navigate]);

  return { pending, signOut };
}
