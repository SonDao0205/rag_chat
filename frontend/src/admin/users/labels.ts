import type { Role } from "../../auth/session";

// Nhãn tiếng Việt theo quy ước thiết kế. Giá trị role trong API vẫn là
// student, lecturer, admin.
export const ROLE_OPTIONS: Array<{ value: Role; label: string }> = [
  { value: "student", label: "Sinh viên" },
  { value: "lecturer", label: "Giảng viên" },
  { value: "admin", label: "Quản trị viên" },
];

// Cột "Quyền tài liệu AI" suy ra từ thứ bậc role theo G6.
export const ACCESS_SCOPE_LABEL: Record<Role, string> = {
  student: "Tài liệu dành cho Sinh viên",
  lecturer: "Tài liệu Sinh viên và Giảng viên",
  admin: "Toàn bộ kho tài liệu",
};

export function roleLabelOf(role: Role): string {
  return ROLE_OPTIONS.find((option) => option.value === role)?.label ?? role;
}

export const ROLE_BADGE_CLASS: Record<Role, string> = {
  student: "bg-light-surface-container text-light-on-surface",
  lecturer: "bg-light-tertiary-container text-light-on-tertiary-container",
  admin: "bg-light-primary text-light-on-primary",
};
