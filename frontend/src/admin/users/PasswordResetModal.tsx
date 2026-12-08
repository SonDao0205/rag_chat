import { useState, type FormEvent } from "react";
import { resetPassword, type AdminUser } from "./api";
import { messageForAdminError } from "./messages";
import { FIELD_INPUT, FIELD_LABEL, MODAL_PRIMARY_BUTTON, MODAL_SECONDARY_BUTTON, Modal } from "./Modal";

interface PasswordResetModalProps {
  user: AdminUser;
  onClose: () => void;
  onReset: (userId: string) => void;
  onSessionError: (error: unknown) => boolean;
}

// Đặt lại mật khẩu tạm chưa có trong thiết kế, dựng bằng modal cùng kiểu
// theo G4. Mật khẩu tạm do Admin nhập và backend chỉ trả lại trạng thái, không
// trả mật khẩu, nên màn hình hiển thị đúng giá trị vừa gửi đúng một lần.
export function PasswordResetModal({ user, onClose, onReset, onSessionError }: PasswordResetModalProps) {
  const [temporaryPassword, setTemporaryPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [issuedPassword, setIssuedPassword] = useState<string | null>(null);
  const [revokedSessions, setRevokedSessions] = useState(0);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) {
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      const result = await resetPassword(user.user_id, temporaryPassword);
      setIssuedPassword(temporaryPassword);
      setRevokedSessions(result.revoked_sessions);
    } catch (caught) {
      if (!onSessionError(caught)) {
        setError(messageForAdminError(caught));
      }
    } finally {
      setSubmitting(false);
    }
  }

  if (issuedPassword !== null) {
    return (
      <Modal
        title="Đã đặt lại mật khẩu tạm"
        description={user.email}
        onClose={() => {
          onReset(user.user_id);
          onClose();
        }}
        footer={
          <button
            type="button"
            className={MODAL_PRIMARY_BUTTON}
            onClick={() => {
              onReset(user.user_id);
              onClose();
            }}
          >
            Đã ghi nhận
          </button>
        }
      >
        <p className="font-body text-body-md text-light-on-surface-variant">
          Chuyển mật khẩu tạm dưới đây cho người dùng. Giá trị chỉ hiển thị lần này và người dùng phải đổi ở lần đăng
          nhập kế tiếp.
        </p>
        <p className="px-gutter-md py-gutter-sm rounded-DEFAULT bg-light-surface-container-low border border-light-outline-variant font-mono text-mono-md text-light-on-surface break-all">
          {issuedPassword}
        </p>
        {revokedSessions > 0 && (
          <p className="font-body text-body-sm text-light-on-surface-variant">
            Đã thu hồi {revokedSessions} phiên đang mở của tài khoản.
          </p>
        )}
      </Modal>
    );
  }

  return (
    <Modal
      title="Đặt lại mật khẩu tạm"
      description={user.email}
      onClose={onClose}
      footer={
        <>
          <button type="button" onClick={onClose} className={MODAL_SECONDARY_BUTTON}>
            Hủy
          </button>
          <button type="submit" form="reset-password-form" disabled={submitting} className={MODAL_PRIMARY_BUTTON}>
            {submitting ? "Đang đặt lại…" : "Đặt lại mật khẩu"}
          </button>
        </>
      }
    >
      {error !== null && (
        <p role="alert" className="px-gutter-md py-gutter-sm rounded-DEFAULT bg-light-error-container text-light-on-error-container font-body text-body-md">
          {error}
        </p>
      )}
      <form id="reset-password-form" className="flex flex-col gap-gutter-md" onSubmit={handleSubmit}>
        <label className="flex flex-col gap-gutter-xs">
          <span className={FIELD_LABEL}>Mật khẩu tạm mới</span>
          <input
            type="text"
            required
            value={temporaryPassword}
            onChange={(event) => setTemporaryPassword(event.target.value)}
            placeholder="Mật khẩu tạm người dùng phải đổi ở lần đăng nhập kế tiếp"
            className={FIELD_INPUT + " font-mono text-mono-md"}
          />
        </label>
        <p className="font-body text-body-sm text-light-on-surface-variant">
          Đặt lại mật khẩu sẽ thu hồi mọi phiên đang mở và bắt người dùng đổi mật khẩu ở lần đăng nhập kế tiếp.
        </p>
      </form>
    </Modal>
  );
}
