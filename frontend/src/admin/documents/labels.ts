import type { Role } from "../../auth/session";
import type { JobStatus } from "./api";

export const MAX_UPLOAD_BYTES = 30 * 1024 * 1024;

// access_role là role thấp nhất được dùng tài liệu (G6). Nhãn nêu cả các role cao hơn.
export const ACCESS_ROLE_OPTIONS: Array<{ value: Role; label: string }> = [
  { value: "student", label: "Sinh viên, Giảng viên và Quản trị viên" },
  { value: "lecturer", label: "Giảng viên và Quản trị viên" },
  { value: "admin", label: "Chỉ Quản trị viên" },
];

export function accessRoleLabel(role: Role): string {
  return ACCESS_ROLE_OPTIONS.find((option) => option.value === role)?.label ?? role;
}

export const JOB_STATUS_LABEL: Record<JobStatus, string> = {
  queued: "Đang chờ",
  processing: "Đang xử lý",
  ready: "Sẵn sàng",
  failed: "Lỗi nạp",
};

export const JOB_BADGE_CLASS: Record<JobStatus, string> = {
  queued: "bg-light-surface-container-high text-light-on-surface-variant",
  processing: "bg-light-tertiary-container text-light-on-tertiary-container",
  ready: "bg-light-secondary-container text-light-on-secondary-container",
  failed: "bg-light-error-container text-light-on-error-container",
};

export function jobLabel(status: JobStatus, queuePosition: number | null): string {
  const base = JOB_STATUS_LABEL[status];
  return queuePosition !== null && (status === "queued" || status === "processing")
    ? base + " · vị trí " + queuePosition
    : base;
}

// Định dạng suy ra từ đuôi tệp trong file_url.
export function formatOfFile(fileUrl: string | undefined): string {
  const match = /\.([A-Za-z0-9]+)$/.exec(fileUrl ?? "");
  return match?.[1] !== undefined ? match[1].toUpperCase() : "—";
}

// "2026-09-01" thành "01/09/2026".
export function formatDate(iso: string): string {
  const [year, month, day] = iso.split("-");
  return year !== undefined && month !== undefined && day !== undefined ? day + "/" + month + "/" + year : iso;
}

export function formatValidity(effectiveDate: string, expiresOn: string | null): string {
  return expiresOn === null
    ? formatDate(effectiveDate) + " → không thời hạn"
    : formatDate(effectiveDate) + " → " + formatDate(expiresOn);
}

export function formatCohorts(cohorts: string[]): string {
  return cohorts.length === 0 ? "Áp dụng chung" : cohorts.join(", ");
}

// Nhập khóa tuyển sinh cách nhau bằng dấu phẩy hoặc khoảng trắng; rỗng là áp dụng chung.
export function parseCohorts(text: string): string[] {
  const seen = new Set<string>();
  for (const part of text.split(/[\s,;]+/)) {
    if (part !== "") {
      seen.add(part);
    }
  }
  return [...seen];
}
