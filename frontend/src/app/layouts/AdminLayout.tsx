import { NavLink, Outlet } from "react-router";
import { Link } from "react-router";
import { BrandMark } from "./BrandMark";
import { UserCard } from "../../auth/UserCard";
import { useLogout } from "../../auth/useLogout";
import { useSession } from "../../auth/useSession";
import { getAdminNavItems } from "../features";

// Khung quản trị theo design/admin_management_user_set_role.html: thanh bên có
// thương hiệu, điều hướng, thẻ người dùng và nút mở cổng hỏi đáp.
export function AdminLayout() {
  const session = useSession();
  const { pending, signOut } = useLogout();

  const navItems = [
    { label: "Người dùng", to: "/admin/users", icon: "manage_accounts" },
    { label: "Tài liệu", to: "/admin/documents", icon: "library_books" },
    ...getAdminNavItems().map((item) => ({ ...item, icon: "extension" })),
  ];

  return (
    <div className="min-h-screen grid grid-cols-1 lg:grid-cols-[288px_1fr]">
      <aside className="bg-light-surface-container-low border-r border-light-outline-variant flex flex-col justify-between p-gutter-md gap-gutter-lg">
        <div className="flex flex-col gap-gutter-md">
          <BrandMark subtitle="Cổng quản trị tri thức" />

          <nav aria-label="Điều hướng quản trị" className="flex flex-col gap-gutter-xs mt-gutter-sm">
            {navItems.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  "w-full px-gutter-md py-gutter-sm rounded-DEFAULT flex items-center gap-gutter-sm transition-colors duration-state-change " +
                  (isActive
                    ? "bg-light-secondary-container text-light-on-secondary-container font-label text-label-lg"
                    : "text-light-on-surface hover:bg-light-surface-container font-body text-body-md")
                }
              >
                <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                  {item.icon}
                </span>
                <span>{item.label}</span>
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="border-t border-light-outline-variant pt-gutter-md flex flex-col gap-gutter-sm">
          {session !== null && <UserCard session={session} />}

          <Link
            to="/chat"
            className="w-full inline-flex items-center justify-between px-gutter-md py-gutter-xs rounded-full bg-light-surface-container-lowest border border-light-outline-variant text-light-on-surface hover:bg-light-surface-container transition-colors duration-state-change"
          >
            <span className="inline-flex items-center gap-gutter-xs">
              <span className="material-symbols-outlined text-[16px] text-light-primary" aria-hidden="true">
                forum
              </span>
              <span className="font-label text-label-md">Mở Cổng Hỏi Đáp</span>
            </span>
            <span className="material-symbols-outlined text-[16px] text-light-on-surface-variant" aria-hidden="true">
              arrow_forward
            </span>
          </Link>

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

      <main aria-label="Quản trị" className="bg-light-surface px-gutter-xl py-gutter-lg">
        <Outlet />
      </main>
    </div>
  );
}
