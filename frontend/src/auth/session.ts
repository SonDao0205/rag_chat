import { setAuthTokenProvider } from "../app/api/token";

export type Role = "student" | "lecturer" | "admin";

export interface AuthUser {
  user_id: string;
  email: string;
  full_name: string;
  role: Role;
  cohort: string | null;
  status: "active" | "locked";
  is_change_pass: boolean;
}

// Hình dạng phản hồi auth.login 1.0.0 đã duyệt.
export interface AuthSession {
  access_token: string;
  token_type: string;
  expires_at: string;
  role: Role;
  is_change_pass: boolean;
  cohort: string | null;
  user: AuthUser;
}

const STORAGE_KEY = "rag.session";

function isRole(value: unknown): value is Role {
  return value === "student" || value === "lecturer" || value === "admin";
}

function parseSession(raw: string): AuthSession | null {
  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch {
    return null;
  }
  if (typeof parsed !== "object" || parsed === null) {
    return null;
  }
  const candidate = parsed as Partial<AuthSession>;
  const user = candidate.user as Partial<AuthUser> | undefined;
  if (
    typeof candidate.access_token !== "string" ||
    !isRole(candidate.role) ||
    typeof candidate.is_change_pass !== "boolean" ||
    user === undefined ||
    typeof user.user_id !== "string"
  ) {
    return null;
  }
  return parsed as AuthSession;
}

function isExpired(session: AuthSession): boolean {
  const expiresAt = Date.parse(session.expires_at);
  return Number.isFinite(expiresAt) && expiresAt <= Date.now();
}

function readStoredSession(): AuthSession | null {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (raw === null) {
      return null;
    }
    const session = parseSession(raw);
    if (session === null || isExpired(session)) {
      sessionStorage.removeItem(STORAGE_KEY);
      return null;
    }
    return session;
  } catch {
    return null;
  }
}

let current: AuthSession | null = readStoredSession();
const listeners = new Set<() => void>();

export function getSession(): AuthSession | null {
  return current;
}

export function subscribeSession(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

// Phiên lưu trong sessionStorage: mất khi đóng tab, dùng chung giữa các route
// trong cùng tab. Backend vẫn kiểm tra JWT và trạng thái phiên mỗi request.
export function setSession(next: AuthSession | null): void {
  current = next;
  try {
    if (next === null) {
      sessionStorage.removeItem(STORAGE_KEY);
    } else {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    }
  } catch {
    // Trình duyệt chặn storage vẫn dùng được phiên trong bộ nhớ của tab.
  }
  listeners.forEach((listener) => listener());
}

// Bàn giao cho tính năng sau: nơi đọc phiên và route mặc định theo role.
export function landingPathFor(role: Role): string {
  return role === "admin" ? "/admin/users" : "/chat";
}

const ROLE_LABELS: Record<Role, string> = {
  student: "Sinh viên",
  lecturer: "Giảng viên",
  admin: "Quản trị viên",
};

export function roleLabel(role: Role): string {
  return ROLE_LABELS[role];
}

// Chữ viết tắt cho thẻ người dùng ở thanh bên, theo cách thiết kế hiển thị
// hai chữ cái đầu của họ tên.
export function initialsOf(fullName: string): string {
  const words = fullName
    .trim()
    .split(/\s+/)
    .filter((word) => word !== "");
  if (words.length === 0) {
    return "?";
  }
  const first = words[0] ?? "";
  const last = words.length > 1 ? (words[words.length - 1] ?? "") : "";
  return (first.charAt(0) + last.charAt(0)).toUpperCase();
}

setAuthTokenProvider(() => current?.access_token ?? null);
