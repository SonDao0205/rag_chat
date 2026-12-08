import { useState, type FormEvent } from "react";
import { createUser, type AdminUser } from "./api";
import { ROLE_OPTIONS } from "./labels";
import { messageForAdminError } from "./messages";
import { FIELD_INPUT, FIELD_LABEL, MODAL_PRIMARY_BUTTON, MODAL_SECONDARY_BUTTON, Modal } from "./Modal";
import type { Role } from "../../auth/session";

interface CreateUserModalProps {
  onClose: () => void;
  onCreated: (user: AdminUser) => void;
  onSessionError: (error: unknown) => boolean;
}

// Modal cấp tài khoản theo design/admin_management_modal_add_user.html, thêm
// trường khóa tuyển sinh (cohort) theo P1-C.3 và G5.
export function CreateUserModal({ onClose, onCreated, onSessionError }: CreateUserModalProps) {
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<Role>("student");
  const [cohort, setCohort] = useState("");
  const [temporaryPassword, setTemporaryPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) {
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      const user = await createUser({
        email: email.trim().toLowerCase(),
        full_name: fullName.trim(),
        role,
        cohort: cohort.trim() === "" ? null : cohort.trim(),
        temporary_password: temporaryPassword,
      });
      onCreated(user);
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
      title="Cấp tài khoản mới"
      description="Tài khoản do Quản trị viên cấp trực tiếp, người dùng không tự đăng ký."
      onClose={onClose}
      footer={
        <>
          <button type="button" onClick={onClose} className={MODAL_SECONDARY_BUTTON}>
            Hủy
          </button>
          <button type="submit" form="create-user-form" disabled={submitting} className={MODAL_PRIMARY_BUTTON}>
            {submitting ? "Đang cấp…" : "Cấp tài khoản"}
          </button>
        </>
      }
    >
      {error !== null && (
        <p role="alert" className="px-gutter-md py-gutter-sm rounded-DEFAULT bg-light-error-container text-light-on-error-container font-body text-body-md">
          {error}
        </p>
      )}
      <form id="create-user-form" className="flex flex-col gap-gutter-md" onSubmit={handleSubmit}>
        <label className="flex flex-col gap-gutter-xs">
          <span className={FIELD_LABEL}>Họ và tên</span>
          <input
            type="text"
            required
            placeholder="Ví dụ: Lê Hoàng Nam"
            value={fullName}
            onChange={(event) => setFullName(event.target.value)}
            className={FIELD_INPUT}
          />
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className={FIELD_LABEL}>Email</span>
          <input
            type="email"
            required
            placeholder="name@example.com"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className={FIELD_INPUT}
          />
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className={FIELD_LABEL}>Vai trò</span>
          <select
            value={role}
            onChange={(event) => setRole(event.target.value as Role)}
            className={FIELD_INPUT}
          >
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
            placeholder="Ví dụ: K2023 (để trống nếu không áp dụng)"
            value={cohort}
            onChange={(event) => setCohort(event.target.value)}
            className={FIELD_INPUT}
          />
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className={FIELD_LABEL}>Mật khẩu tạm thời</span>
          <input
            type="text"
            required
            placeholder="Mật khẩu tạm người dùng phải đổi ở lần đăng nhập đầu"
            value={temporaryPassword}
            onChange={(event) => setTemporaryPassword(event.target.value)}
            className={FIELD_INPUT + " font-mono text-mono-md"}
          />
        </label>
      </form>
    </Modal>
  );
}
