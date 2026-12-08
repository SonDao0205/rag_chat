import { useState, type FormEvent } from "react";
import { updateUser, type AdminUser, type UpdateUserInput } from "./api";
import { ROLE_OPTIONS } from "./labels";
import { messageForAdminError } from "./messages";
import { FIELD_INPUT, FIELD_LABEL, MODAL_PRIMARY_BUTTON, MODAL_SECONDARY_BUTTON, Modal } from "./Modal";
import type { Role } from "../../auth/session";

interface EditUserModalProps {
  user: AdminUser;
  onClose: () => void;
  onUpdated: (user: AdminUser, notice: string) => void;
  onSessionError: (error: unknown) => boolean;
}

// Modal sửa tài khoản theo design/admin_management_user_set_role.html, bổ sung
// khóa tuyển sinh và trạng thái theo G5.
export function EditUserModal({ user, onClose, onUpdated, onSessionError }: EditUserModalProps) {
  const [fullName, setFullName] = useState(user.full_name);
  const [role, setRole] = useState<Role>(user.role);
  const [cohort, setCohort] = useState(user.cohort ?? "");
  const [status, setStatus] = useState(user.status);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) {
      return;
    }
    setError(null);
    const patch: UpdateUserInput = {};
    if (fullName.trim() !== user.full_name) {
      patch.full_name = fullName.trim();
    }
    if (role !== user.role) {
      patch.role = role;
    }
    const nextCohort = cohort.trim() === "" ? null : cohort.trim();
    if (nextCohort !== user.cohort) {
      patch.cohort = nextCohort;
    }
    if (status !== user.status) {
      patch.status = status;
    }
    if (Object.keys(patch).length === 0) {
      onClose();
      return;
    }
    setSubmitting(true);
    try {
      const result = await updateUser(user.user_id, patch);
      const revoked = result.revoked_sessions ?? 0;
      const notice =
        revoked > 0
          ? "Đã cập nhật tài khoản và thu hồi " + revoked + " phiên đang mở."
          : "Đã cập nhật tài khoản.";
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
      title="Sửa thông tin tài khoản"
      description={user.email}
      onClose={onClose}
      footer={
        <>
          <button type="button" onClick={onClose} className={MODAL_SECONDARY_BUTTON}>
            Hủy
          </button>
          <button type="submit" form="edit-user-form" disabled={submitting} className={MODAL_PRIMARY_BUTTON}>
            {submitting ? "Đang cập nhật…" : "Cập nhật"}
          </button>
        </>
      }
    >
      {error !== null && (
        <p role="alert" className="px-gutter-md py-gutter-sm rounded-DEFAULT bg-light-error-container text-light-on-error-container font-body text-body-md">
          {error}
        </p>
      )}
      <form id="edit-user-form" className="flex flex-col gap-gutter-md" onSubmit={handleSubmit}>
        <label className="flex flex-col gap-gutter-xs">
          <span className={FIELD_LABEL}>Họ và tên</span>
          <input
            type="text"
            required
            value={fullName}
            onChange={(event) => setFullName(event.target.value)}
            className={FIELD_INPUT}
          />
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className={FIELD_LABEL}>Vai trò</span>
          <select value={role} onChange={(event) => setRole(event.target.value as Role)} className={FIELD_INPUT}>
            {ROLE_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className={FIELD_LABEL}>Khóa tuyển sinh</span>
          <input
            type="text"
            placeholder="Để trống nếu không áp dụng"
            value={cohort}
            onChange={(event) => setCohort(event.target.value)}
            className={FIELD_INPUT}
          />
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className={FIELD_LABEL}>Trạng thái</span>
          <select
            value={status}
            onChange={(event) => setStatus(event.target.value as AdminUser["status"])}
            className={FIELD_INPUT}
          >
            <option value="active">Hoạt động</option>
            <option value="locked">Đã khóa</option>
          </select>
          <span className="font-body text-body-sm text-light-on-surface-variant">
            Khóa tài khoản hoặc đổi vai trò sẽ thu hồi mọi phiên đang mở.
          </span>
        </label>
      </form>
    </Modal>
  );
}
