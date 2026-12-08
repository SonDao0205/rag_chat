import type { ReactNode } from "react";

interface AuthShellProps {
  title: string;
  description: string;
  children: ReactNode;
}

// Khung hai cột của design/login.html, dùng chung cho đăng nhập và đổi mật
// khẩu. Thương hiệu hiển thị "RAG" theo G2; không nhắc trường hay năm học.
export function AuthShell({ title, description, children }: AuthShellProps) {
  return (
    <main className="min-h-screen grid grid-cols-1 lg:grid-cols-12">
      <section
        aria-label="Giới thiệu hệ thống"
        className="lg:col-span-5 bg-light-primary text-light-on-primary p-gutter-xl flex flex-col justify-between gap-gutter-xl"
      >
        <div className="flex items-center gap-gutter-sm">
          <div className="w-10 h-10 rounded-DEFAULT bg-light-primary-container border border-light-on-primary-container text-light-on-primary flex items-center justify-center shrink-0">
            <span className="material-symbols-outlined text-[22px]" aria-hidden="true">
              school
            </span>
          </div>
          <p className="font-title text-title-md text-light-on-primary leading-tight">RAG</p>
        </div>

        <div className="flex flex-col gap-gutter-md max-w-md">
          <h1 className="font-headline text-headline-lg text-light-on-primary text-balance">
            Tra cứu tài liệu nhà trường nhanh chóng, chính xác theo phân quyền.
          </h1>
          <p className="font-body text-body-md text-light-on-primary-container text-pretty">
            Hệ thống hỏi đáp AI sử dụng kho văn bản nội bộ đã được kiểm duyệt. Tài khoản và quyền
            truy cập tài liệu được cấp trực tiếp bởi Quản trị viên.
          </p>

          <div className="flex flex-col gap-gutter-sm pt-gutter-md border-t border-light-primary-container">
            <div className="flex items-center gap-gutter-sm">
              <span
                className="material-symbols-outlined text-[18px] text-light-on-primary-container"
                aria-hidden="true"
              >
                verified_user
              </span>
              <span className="font-body text-body-sm text-light-on-primary">
                Phân quyền tài liệu theo vai trò (Sinh viên, Giảng viên, Quản trị viên)
              </span>
            </div>
            <div className="flex items-center gap-gutter-sm">
              <span
                className="material-symbols-outlined text-[18px] text-light-on-primary-container"
                aria-hidden="true"
              >
                menu_book
              </span>
              <span className="font-body text-body-sm text-light-on-primary">
                Trích dẫn nguồn văn bản, số trang và điều khoản cụ thể
              </span>
            </div>
            <div className="flex items-center gap-gutter-sm">
              <span
                className="material-symbols-outlined text-[18px] text-light-on-primary-container"
                aria-hidden="true"
              >
                lock
              </span>
              <span className="font-body text-body-sm text-light-on-primary">
                Không hỗ trợ tự đăng ký bên ngoài phạm vi nhà trường
              </span>
            </div>
          </div>
        </div>

        <p className="font-mono text-mono-md text-light-on-primary-container">Cổng thông tin nội bộ</p>
      </section>

      <section
        aria-label="Khu vực biểu mẫu"
        className="lg:col-span-7 bg-light-surface flex items-center justify-center p-gutter-xl"
      >
        <div className="w-full max-w-md bg-light-surface-container-lowest border border-light-outline-variant rounded-md p-gutter-xl flex flex-col gap-gutter-lg">
          <header className="flex flex-col gap-gutter-xs">
            <h2 className="font-headline text-headline-md text-light-on-surface">{title}</h2>
            <p className="font-body text-body-md text-light-on-surface-variant text-pretty">{description}</p>
          </header>
          {children}
        </div>
      </section>
    </main>
  );
}

export function FormAlert({ tone, children }: { tone: "error" | "success"; children: ReactNode }) {
  const palette =
    tone === "error"
      ? "bg-light-error-container text-light-on-error-container"
      : "bg-light-secondary-container text-light-on-secondary-container";
  return (
    <p role="alert" className={"px-gutter-md py-gutter-sm rounded-DEFAULT font-body text-body-md " + palette}>
      {children}
    </p>
  );
}
