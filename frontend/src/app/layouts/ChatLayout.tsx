import { Link, Outlet } from "react-router";
import { BrandMark } from "./BrandMark";
import { UserCard } from "../../auth/UserCard";
import { useLogout } from "../../auth/useLogout";
import { roleLabel } from "../../auth/session";
import { useSession } from "../../auth/useSession";
import { ChatSessionsProvider } from "../../chat/ChatContext";
import { ChatSidebar } from "../../chat/ChatSidebar";

// Khung hỏi đáp theo design/client.html. Thanh bên hiển thị lịch sử phiên
// (P3-H), màn hội thoại nằm trong Outlet; hai bên dùng chung ChatSessionsProvider.
export function ChatLayout() {
  return (
    <ChatSessionsProvider>
      <ChatLayoutFrame />
    </ChatSessionsProvider>
  );
}

function ChatLayoutFrame() {
  const session = useSession();
  const { pending, signOut } = useLogout();

  return (
    <div className="min-h-screen grid grid-cols-1 lg:grid-cols-[288px_1fr]">
      <aside className="bg-light-surface-container-low border-r border-light-outline-variant flex flex-col justify-between p-gutter-md gap-gutter-lg">
        <div className="flex flex-col gap-gutter-md">
          <BrandMark subtitle="Cổng hỏi đáp tri thức" />

          <ChatSidebar />
        </div>

        <div className="border-t border-light-outline-variant pt-gutter-md flex flex-col gap-gutter-sm">
          {session !== null && <UserCard session={session} />}

          {session !== null && session.role === "admin" && (
            <Link
              to="/admin/users"
              className="w-full inline-flex items-center justify-between px-gutter-md py-gutter-xs rounded-full bg-light-surface-container-lowest border border-light-outline-variant text-light-on-surface hover:bg-light-surface-container transition-colors duration-state-change"
            >
              <span className="inline-flex items-center gap-gutter-xs">
                <span className="material-symbols-outlined text-[16px] text-light-primary" aria-hidden="true">
                  admin_panel_settings
                </span>
                <span className="font-label text-label-md">Chuyển sang Admin</span>
              </span>
              <span className="material-symbols-outlined text-[16px] text-light-on-surface-variant" aria-hidden="true">
                arrow_forward
              </span>
            </Link>
          )}

          <button
            type="button"
            onClick={() => void signOut()}
            disabled={pending}
            className="w-full inline-flex items-center gap-gutter-xs px-gutter-md py-gutter-xs rounded-full text-light-on-surface-variant hover:bg-light-surface-container font-label text-label-md transition-colors duration-state-change disabled:opacity-50"
          >
            <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
              logout
            </span>
            <span>{pending ? "Đang đăng xuất…" : "Đăng xuất"}</span>
          </button>
        </div>
      </aside>

      <main aria-label="Hỏi đáp" className="flex flex-col bg-light-surface">
        <header className="border-b border-light-outline-variant bg-light-surface-container-lowest px-gutter-xl py-gutter-md flex flex-wrap items-center justify-between gap-gutter-md">
          <div className="flex flex-col gap-gutter-xs">
            <h1 className="font-headline text-headline-md text-light-on-surface">Cổng hỏi đáp</h1>
            <p className="font-body text-body-sm text-light-on-surface-variant">
              Tra cứu tài liệu theo quyền truy cập của tài khoản.
            </p>
          </div>
          {session !== null && (
            <span className="inline-flex items-center gap-gutter-xs px-gutter-md py-gutter-xs rounded-full bg-light-secondary-container text-light-on-secondary-container">
              <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                person
              </span>
              <span className="font-label text-label-md">{"Chế độ: " + roleLabel(session.role)}</span>
            </span>
          )}
        </header>

        <div className="flex-1 px-gutter-xl py-gutter-lg">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
