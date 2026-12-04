// Hook nhận token. Nơi lưu token do tính năng xác thực (P1) quyết định,
// tầng giao tiếp chỉ đọc qua provider đã đăng ký.
export type AuthTokenProvider = () => string | null;

let tokenProvider: AuthTokenProvider = () => null;

export function setAuthTokenProvider(provider: AuthTokenProvider): void {
  tokenProvider = provider;
}

export function getAuthToken(): string | null {
  return tokenProvider();
}
