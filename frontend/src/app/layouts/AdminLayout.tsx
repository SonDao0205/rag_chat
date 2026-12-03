import { NavLink, Outlet } from "react-router";
import { getAdminNavItems } from "../features";

// Khung quản trị với điều hướng. Hai mục cố định là chỗ trống cho tính năng
// người dùng (P1) và tài liệu (P2); tính năng đăng ký thêm qua features.ts.
export function AdminLayout() {
  const navItems = [
    { label: "Người dùng", to: "/admin/users" },
    { label: "Tài liệu", to: "/admin/documents" },
    ...getAdminNavItems(),
  ];
  return (
    <div className="admin-layout">
      <aside>
        <nav aria-label="Điều hướng quản trị">
          {navItems.map((item) => (
            <NavLink key={item.to} to={item.to}>
              {item.label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <main>
        <Outlet />
      </main>
    </div>
  );
}
