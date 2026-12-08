import { useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router";
import { ApiError } from "../app/api/errors";
import { changePassword, logout } from "./api";
import { AuthShell, FormAlert } from "./AuthShell";
import { setSession } from "./session";
import { useSession } from "./useSession";

// Thiết kế chưa có màn đổi mật khẩu, dựng bằng khung và form của
// design/login.html theo P1-C.2. Đổi xong backend thu hồi phiên nên người
// dùng đăng nhập lại bằng mật khẩu mới.
export function ChangePasswordPage() {
  const navigate = useNavigate();
  const session = useSession();
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [completed, setCompleted] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) {
      return;
    }
    setError(null);
    if (newPassword !== confirmPassword) {
      setError("Mật khẩu xác nhận không khớp.");
      return;
    }
    setSubmitting(true);
    try {
      await changePassword({ current_password: currentPassword, new_password: newPassword });
      // Backend thu hồi mọi phiên sau khi đổi mật khẩu, nên phiên cục bộ bị xoá.
      // Đặt trạng thái hoàn tất cùng lúc để màn này giữ được thông báo thành
      // công thay vì bị đẩy về màn đăng nhập ngay.
      setCompleted(true);
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setSession(null);
    } catch (caught) {
      setError(messageForChangeError(caught));
    } finally {
      setSubmitting(false);
    }
  }

  async function handleLogout() {
    try {
      await logout();
    } catch {
      // Đăng xuất vẫn phải xoá phiên cục bộ khi backend không phản hồi.
    }
    setSession(null);
    navigate("/login", { replace: true });
  }

  if (completed) {
    return (
      <AuthShell
        title="Đổi mật khẩu"
        description="Phiên đăng nhập đã kết thúc để bảo vệ tài khoản sau khi đổi mật khẩu."
      >
        <FormAlert tone="success">
          Đổi mật khẩu thành công. Vui lòng đăng nhập lại bằng mật khẩu mới.
        </FormAlert>
        <button
          type="button"
          onClick={() => navigate("/login", { replace: true })}
          className="w-full inline-flex items-center justify-center gap-gutter-sm px-gutter-lg py-gutter-sm rounded-full bg-light-primary text-light-on-primary font-label text-label-lg hover:bg-light-primary-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary transition-colors duration-state-change"
        >
          <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
            login
          </span>
          <span>Đăng nhập lại</span>
        </button>
      </AuthShell>
    );
  }

  // Màn này chỉ cần phiên còn hiệu lực, không kiểm tra is_change_pass vì đây
  // là nơi người dùng hoàn tất yêu cầu đổi mật khẩu tạm.
  if (session === null) {
    return <Navigate to="/login" replace />;
  }

  return (
    <AuthShell
      title="Đổi mật khẩu"
      description={
        session.user.email !== ""
          ? "Tài khoản " + session.user.email + " cần đổi mật khẩu tạm trước khi sử dụng hệ thống."
          : "Đổi mật khẩu tạm trước khi sử dụng hệ thống."
      }
    >
      <PasswordForm
        currentPassword={currentPassword}
        newPassword={newPassword}
        confirmPassword={confirmPassword}
        submitting={submitting}
        error={error}
        onCurrentPasswordChange={setCurrentPassword}
        onNewPasswordChange={setNewPassword}
        onConfirmPasswordChange={setConfirmPassword}
        onSubmit={handleSubmit}
      />

      <button
        type="button"
        onClick={handleLogout}
        className="inline-flex items-center justify-center gap-gutter-sm px-gutter-lg py-gutter-sm rounded-full bg-light-surface-container-lowest border border-light-outline-variant text-light-on-surface font-label text-label-lg hover:bg-light-surface-container transition-colors duration-state-change"
      >
        <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
          logout
        </span>
        <span>Đăng xuất</span>
      </button>
    </AuthShell>
  );
}

interface PasswordFormProps {
  currentPassword: string;
  newPassword: string;
  confirmPassword: string;
  submitting: boolean;
  error: string | null;
  onCurrentPasswordChange: (value: string) => void;
  onNewPasswordChange: (value: string) => void;
  onConfirmPasswordChange: (value: string) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
}

function PasswordForm({
  currentPassword,
  newPassword,
  confirmPassword,
  submitting,
  error,
  onCurrentPasswordChange,
  onNewPasswordChange,
  onConfirmPasswordChange,
  onSubmit,
}: PasswordFormProps) {
  return (
    <>
      {error !== null && <FormAlert tone="error">{error}</FormAlert>}

      <form className="flex flex-col gap-gutter-md" onSubmit={onSubmit}>
        <div className="flex flex-col gap-gutter-xs">
          <label htmlFor="current-password" className="font-label text-label-md text-light-on-surface">
            Mật khẩu hiện tại
          </label>
          <input
            id="current-password"
            type="password"
            required
            autoComplete="current-password"
            value={currentPassword}
            onChange={(event) => onCurrentPasswordChange(event.target.value)}
            className="w-full rounded-DEFAULT bg-light-surface-container-lowest border border-light-outline-variant px-gutter-md py-gutter-sm font-body text-body-md text-light-on-surface focus:border-light-primary focus:ring-1 focus:ring-light-primary"
          />
        </div>

        <div className="flex flex-col gap-gutter-xs">
          <label htmlFor="new-password" className="font-label text-label-md text-light-on-surface">
            Mật khẩu mới
          </label>
          <input
            id="new-password"
            type="password"
            required
            minLength={10}
            autoComplete="new-password"
            value={newPassword}
            onChange={(event) => onNewPasswordChange(event.target.value)}
            className="w-full rounded-DEFAULT bg-light-surface-container-lowest border border-light-outline-variant px-gutter-md py-gutter-sm font-body text-body-md text-light-on-surface focus:border-light-primary focus:ring-1 focus:ring-light-primary"
          />
          <span className="font-body text-body-sm text-light-on-surface-variant">
            Tối thiểu 10 ký tự.
          </span>
        </div>

        <div className="flex flex-col gap-gutter-xs">
          <label htmlFor="confirm-password" className="font-label text-label-md text-light-on-surface">
            Xác nhận mật khẩu mới
          </label>
          <input
            id="confirm-password"
            type="password"
            required
            autoComplete="new-password"
            value={confirmPassword}
            onChange={(event) => onConfirmPasswordChange(event.target.value)}
            className="w-full rounded-DEFAULT bg-light-surface-container-lowest border border-light-outline-variant px-gutter-md py-gutter-sm font-body text-body-md text-light-on-surface focus:border-light-primary focus:ring-1 focus:ring-light-primary"
          />
        </div>

        <button
          type="submit"
          disabled={submitting}
          className="w-full inline-flex items-center justify-center gap-gutter-sm px-gutter-lg py-gutter-sm rounded-full bg-light-primary text-light-on-primary font-label text-label-lg hover:bg-light-primary-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary transition-colors duration-state-change disabled:opacity-60"
        >
          <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
            key
          </span>
          <span>{submitting ? "Đang cập nhật…" : "Xác nhận đổi mật khẩu"}</span>
        </button>
      </form>
    </>
  );
}

function messageForChangeError(error: unknown): string {
  if (!(error instanceof ApiError)) {
    return "Đổi mật khẩu không thành công. Vui lòng thử lại.";
  }
  if (error.code === "invalid_credentials") {
    return "Mật khẩu hiện tại không đúng.";
  }
  if (error.code === "invalid_input") {
    return "Mật khẩu mới không hợp lệ. Dùng tối thiểu 10 ký tự.";
  }
  if (error.kind === "network") {
    return "Không kết nối được tới máy chủ. Kiểm tra kết nối rồi thử lại.";
  }
  return error.message;
}
