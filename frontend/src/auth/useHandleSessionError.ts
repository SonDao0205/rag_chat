import { useCallback } from "react";
import { useNavigate } from "react-router";
import { readSessionFailure } from "./sessionErrors";
import { setSession } from "./session";

// Đưa người dùng về đúng màn khi phiên hết hạn (401) hoặc backend bắt đổi
// mật khẩu tạm (403 password_change_required). Trả true khi đã điều hướng.
export function useHandleSessionError(): (error: unknown) => boolean {
  const navigate = useNavigate();
  return useCallback(
    (error: unknown) => {
      const failure = readSessionFailure(error);
      if (failure === null) {
        return false;
      }
      if (failure.kind === "unauthenticated") {
        setSession(null);
        navigate("/login", { replace: true });
        return true;
      }
      navigate("/change-password", { replace: true });
      return true;
    },
    [navigate],
  );
}
