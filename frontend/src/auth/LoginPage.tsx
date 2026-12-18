import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { ApiError } from "../app/api/errors";
import { login } from "./api";
import { AuthShell, FormAlert } from "./AuthShell";
import { landingPathFor, setSession } from "./session";

// Màn đăng nhập theo design/login.html, áp G2 (thương hiệu "RAG") và G3
// (email thay tên đăng nhập, bỏ ô duy trì đăng nhập).
export function LoginPage() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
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
      const session = await login({ email: email.trim().toLowerCase(), password });
      setSession(session);
      if (!session.is_change_pass) {
        navigate("/change-password", { replace: true });
        return;
      }
      navigate(landingPathFor(session.role), { replace: true });
    } catch (caught) {
      setError(messageForLoginError(caught));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthShell
      title="Đăng nhập tài khoản"
      description="Sử dụng tài khoản do Quản trị viên cấp để truy cập hệ thống hỏi đáp."
    >
      {error !== null && <FormAlert tone="error">{error}</FormAlert>}

      <form className="flex flex-col gap-gutter-md" onSubmit={handleSubmit}>
        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface">Email</span>
          <input
            type="email"
            required
            autoComplete="username"
            placeholder="name@example.com"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className="w-full rounded-DEFAULT bg-light-surface-container-lowest border border-light-outline-variant px-gutter-md py-gutter-sm font-body text-body-md text-light-on-surface placeholder:text-light-on-surface-variant focus:border-light-primary focus:ring-1 focus:ring-light-primary"
          />
        </label>

        <div className="flex flex-col gap-gutter-xs">
          <label htmlFor="login-password" className="font-label text-label-md text-light-on-surface">
            Mật khẩu
          </label>
          <div className="relative flex items-center">
            <input
              id="login-password"
              type={showPassword ? "text" : "password"}
              required
              autoComplete="current-password"
              placeholder="Nhập mật khẩu được cấp"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              className="w-full rounded-DEFAULT bg-light-surface-container-lowest border border-light-outline-variant pl-gutter-md pr-10 py-gutter-sm font-body text-body-md text-light-on-surface placeholder:text-light-on-surface-variant focus:border-light-primary focus:ring-1 focus:ring-light-primary"
            />
            <button
              type="button"
              aria-label={showPassword ? "Ẩn mật khẩu" : "Hiện mật khẩu"}
              onClick={() => setShowPassword((value) => !value)}
              className="absolute right-gutter-sm p-gutter-xs text-light-on-surface-variant hover:text-light-on-surface"
            >
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                {showPassword ? "visibility_off" : "visibility"}
              </span>
            </button>
          </div>
        </div>

        <button
          type="submit"
          disabled={submitting}
          className="w-full inline-flex items-center justify-center gap-gutter-sm px-gutter-lg py-gutter-sm rounded-full bg-light-primary text-light-on-primary font-label text-label-lg hover:bg-light-primary-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary transition-colors duration-state-change ease-state-change disabled:opacity-60"
        >
          <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
            login
          </span>
          <span>{submitting ? "Đang đăng nhập…" : "Đăng nhập vào hệ thống"}</span>
        </button>
      </form>
    </AuthShell>
  );
}

function messageForLoginError(error: unknown): string {
  if (!(error instanceof ApiError)) {
    return "Đăng nhập không thành công. Vui lòng thử lại.";
  }
  if (error.status === 429) {
    return error.retryAfterSeconds !== null
      ? "Quá nhiều lần thử đăng nhập. Vui lòng thử lại sau " + error.retryAfterSeconds + " giây."
      : "Quá nhiều lần thử đăng nhập. Vui lòng thử lại sau.";
  }
  if (error.kind === "network") {
    return "Không kết nối được tới máy chủ. Kiểm tra kết nối rồi thử lại.";
  }
  return error.message;
}
