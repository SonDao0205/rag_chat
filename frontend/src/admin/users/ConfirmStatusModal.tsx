import { useState } from "react";
import { updateUser, type AdminUser } from "./api";
import { messageForAdminError } from "./messages";
import { MODAL_DANGER_BUTTON, MODAL_PRIMARY_BUTTON, MODAL_SECONDARY_BUTTON, Modal } from "./Modal";

interface ConfirmStatusModalProps {
  user: AdminUser;
  onClose: () => void;
  onUpdated: (user: AdminUser, notice: string) => void;
  onSessionError: (error: unknown) => boolean;
}

// Modal xác nhận của thiết kế đổi từ xóa tài khoản sang khóa hoặc mở khóa
// theo G5. Khóa luôn thu hồi mọi phiên đang mở.
export function ConfirmStatusModal({ user, onClose, onUpdated, onSessionError }: ConfirmStatusModalProps) {
  const locking = user.status === "active";
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleConfirm() {
    if (submitting) {
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      const result = await updateUser(user.user_id, { status: locking ? "locked" : "active" });
      const revoked = result.revoked_sessions ?? 0;
      let notice = locking ? "Đã khóa tài khoản." : "Đã mở khóa tài khoản.";
      if (locking && revoked > 0) {
        notice = "Đã khóa tài khoản và thu hồi " + revoked + " phiên đang mở.";
      }
      onUpdated(result.user, notice);
    } catch (caught) {
      if (!onSessionError(caught)) {
        setError(messageForAdminError(caught));
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Modal
      title={locking ? "Xác nhận khóa tài khoản" : "Xác nhận mở khóa tài khoản"}
      onClose={onClose}
      footer={
        <>
          <button type="button" onClick={onClose} className={MODAL_SECONDARY_BUTTON}>
            Hủy
          </button>
          <button
            type="button"
            onClick={handleConfirm}
            disabled={submitting}
            className={locking ? MODAL_DANGER_BUTTON : MODAL_PRIMARY_BUTTON}
          >
            {submitting ? "Đang xử lý…" : locking ? "Khóa tài khoản" : "Mở khóa tài khoản"}
          </button>
        </>
      }
    >
      {error !== null && (
        <p role="alert" className="px-gutter-md py-gutter-sm rounded-DEFAULT bg-light-error-container text-light-on-error-container font-body text-body-md">
          {error}
        </p>
      )}
      <p className="font-body text-body-md text-light-on-surface-variant">
        {locking ? (
          <>
            Bạn có chắc chắn muốn khóa tài khoản <strong className="text-light-on-surface">{user.full_name}</strong> (
            {user.email})? Mọi phiên đang mở của tài khoản này sẽ bị thu hồi.
          </>
        ) : (
          <>
            Mở khóa tài khoản <strong className="text-light-on-surface">{user.full_name}</strong> ({user.email})? Người
            dùng có thể đăng nhập lại sau khi mở khóa.
          </>
        )}
      </p>
    </Modal>
  );
}
