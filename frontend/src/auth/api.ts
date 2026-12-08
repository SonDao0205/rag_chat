import { request } from "../app/api/client";
import type { AuthSession } from "./session";

export interface LoginInput {
  email: string;
  password: string;
}

export interface ChangePasswordInput {
  current_password: string;
  new_password: string;
}

// auth.login 1.0.0: định danh là email đã chuẩn hóa chữ thường.
export async function login(input: LoginInput): Promise<AuthSession> {
  return request<AuthSession>("/auth/login", { method: "POST", body: input });
}

// auth.logout 1.0.0: thành công trả 204, backend xoá cookie phiên /uploads/.
export async function logout(): Promise<void> {
  await request<void>("/auth/logout", { method: "POST" });
}

// auth.password_change 1.0.0: thành công trả 204 và backend thu hồi mọi phiên.
export async function changePassword(input: ChangePasswordInput): Promise<void> {
  await request<void>("/auth/password/change", { method: "POST", body: input });
}
