import type { AuthSession } from "../../auth/session";

// Phiên giả với hạn xa để test không phụ thuộc đồng hồ máy. Hình dạng khớp
// phản hồi auth.login 1.0.0 đã duyệt.
const FAR_FUTURE = "2099-01-01T00:00:00Z";

export function sessionFor(role: AuthSession["role"], isChangePass = true): AuthSession {
  const preset = PRESETS[role];
  return {
    access_token: "token-" + role,
    token_type: "Bearer",
    expires_at: FAR_FUTURE,
    role,
    is_change_pass: isChangePass,
    cohort: preset.cohort,
    user: { ...preset, is_change_pass: isChangePass },
  };
}

const PRESETS = {
  student: {
    user_id: "usr_example_01",
    email: "sinhvien.mau@example.com",
    full_name: "Nguyễn Văn Mẫu",
    role: "student" as const,
    cohort: "K2022" as string | null,
    status: "active" as const,
  },
  lecturer: {
    user_id: "usr_example_02",
    email: "giangvien.mau@example.com",
    full_name: "Trần Thị Mẫu",
    role: "lecturer" as const,
    cohort: null as string | null,
    status: "active" as const,
  },
  admin: {
    user_id: "usr_example_03",
    email: "quantri.mau@example.com",
    full_name: "Lê Văn Mẫu",
    role: "admin" as const,
    cohort: null as string | null,
    status: "active" as const,
  },
};

export const STUDENT_SESSION = sessionFor("student");
export const LECTURER_SESSION = sessionFor("lecturer", false);
export const ADMIN_SESSION = sessionFor("admin");
