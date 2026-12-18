import { request } from "../../app/api/client";
import type { Role } from "../../auth/session";

export type UserStatus = "active" | "locked";

export interface AdminUser {
  user_id: string;
  email: string;
  full_name: string;
  role: Role;
  cohort: string | null;
  status: UserStatus;
  is_change_pass: boolean;
}

export interface UsersPage {
  items: AdminUser[];
  total: number;
}

export interface CreateUserInput {
  email: string;
  full_name: string;
  role: Role;
  cohort: string | null;
  temporary_password: string;
}

export interface UpdateUserInput {
  full_name?: string;
  role?: Role;
  cohort?: string | null;
  status?: UserStatus;
}

export interface UpdateUserResult {
  revoked_sessions?: number;
  user: AdminUser;
}

export interface PasswordResetResult {
  revoked_sessions: number;
  user_id: string;
  status: UserStatus;
  is_change_pass: boolean;
}

export interface ImportRowResult {
  row: number;
  status: "created" | "duplicate" | "error";
  email: string;
  user_id?: string;
  temporary_password?: string;
  error?: { code: string; message: string };
}

export interface ImportResult {
  results: ImportRowResult[];
  summary: { total: number; created: number; duplicate: number; errors: number };
}

export interface StatsResponse {
  generated_at: string;
  timezone: string;
  accounts: {
    total: number;
    by_status: { active: number; locked: number };
    by_role: { student: number; lecturer: number; admin: number };
  };
}

// auth.users_list 1.0.0. Hợp đồng chưa có tham số tìm kiếm nên màn hình lọc
// phía client trên danh sách đã tải.
export async function listUsers(): Promise<UsersPage> {
  return request<UsersPage>("/users");
}

// auth.users_create 1.0.0
export async function createUser(input: CreateUserInput): Promise<AdminUser> {
  const result = await request<{ user: AdminUser }>("/users", { method: "POST", body: input });
  return result.user;
}

// auth.users_update 1.0.0. Backend thu hồi phiên khi khóa hoặc đổi role.
export async function updateUser(userId: string, input: UpdateUserInput): Promise<UpdateUserResult> {
  return request<UpdateUserResult>("/users/" + encodeURIComponent(userId), {
    method: "PATCH",
    body: input,
  });
}

// auth.users_password_reset 1.0.0
export async function resetPassword(userId: string, temporaryPassword: string): Promise<PasswordResetResult> {
  return request<PasswordResetResult>(
    "/users/" + encodeURIComponent(userId) + "/password-reset",
    { method: "POST", body: { temporary_password: temporaryPassword } },
  );
}

// auth.users_import 1.0.0: multipart CSV, kết quả theo từng dòng.
export async function importUsers(file: File): Promise<ImportResult> {
  const body = new FormData();
  body.append("file", file);
  return request<ImportResult>("/users/import", { method: "POST", body });
}

// admin.stats 1.0.0: chỉ admin gọi được.
export async function fetchStats(): Promise<StatsResponse> {
  return request<StatsResponse>("/admin/stats");
}
