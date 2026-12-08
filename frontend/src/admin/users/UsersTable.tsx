import type { AdminUser } from "./api";
import { ACCESS_SCOPE_LABEL, ROLE_BADGE_CLASS, roleLabelOf } from "./labels";

interface UsersTableProps {
  items: AdminUser[];
  currentUserId: string | null;
  onEdit: (user: AdminUser) => void;
  onToggleStatus: (user: AdminUser) => void;
  onResetPassword: (user: AdminUser) => void;
}

// Bảng tài khoản theo design/admin_management_user_set_role.html. Nút xóa của
// thiết kế đổi thành khóa hoặc mở khóa theo G5, thêm nút đặt lại mật khẩu tạm.
export function UsersTable({ items, currentUserId, onEdit, onToggleStatus, onResetPassword }: UsersTableProps) {
  return (
    <div className="bg-light-surface-container-lowest border border-light-outline-variant rounded-md overflow-x-auto">
      <table className="w-full text-left border-collapse">
        <thead className="bg-light-surface-container-low border-b border-light-outline-variant">
          <tr>
            <th scope="col" className="py-gutter-sm px-gutter-md font-label text-label-md text-light-on-surface-variant">
              Họ và tên
            </th>
            <th scope="col" className="py-gutter-sm px-gutter-md font-label text-label-md text-light-on-surface-variant">
              Email
            </th>
            <th scope="col" className="py-gutter-sm px-gutter-md font-label text-label-md text-light-on-surface-variant">
              Vai trò
            </th>
            <th scope="col" className="py-gutter-sm px-gutter-md font-label text-label-md text-light-on-surface-variant">
              Quyền tài liệu AI
            </th>
            <th scope="col" className="py-gutter-sm px-gutter-md font-label text-label-md text-light-on-surface-variant">
              Trạng thái
            </th>
            <th scope="col" className="py-gutter-sm px-gutter-md text-right font-label text-label-md text-light-on-surface-variant">
              Thao tác
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-light-outline-variant">
          {items.map((user) => {
            const isSelf = user.user_id === currentUserId;
            return (
              <tr key={user.user_id} className="hover:bg-light-surface-container-low transition-colors duration-state-change">
                <td className="py-gutter-md px-gutter-md font-label text-label-lg text-light-on-surface">
                  <div className="flex flex-col gap-gutter-xs">
                    <span>{user.full_name}</span>
                    {user.cohort !== null && (
                      <span className="font-mono text-mono-md text-light-on-surface-variant">Khóa {user.cohort}</span>
                    )}
                  </div>
                </td>
                <td className="py-gutter-md px-gutter-md font-mono text-mono-md text-light-on-surface-variant">{user.email}</td>
                <td className="py-gutter-md px-gutter-md">
                  <span
                    className={
                      "inline-flex items-center px-gutter-sm py-0.5 rounded-full font-label text-label-sm " +
                      ROLE_BADGE_CLASS[user.role]
                    }
                  >
                    {roleLabelOf(user.role)}
                  </span>
                </td>
                <td className="py-gutter-md px-gutter-md font-body text-body-md text-light-on-surface-variant">
                  {ACCESS_SCOPE_LABEL[user.role]}
                </td>
                <td className="py-gutter-md px-gutter-md">
                  <StatusBadge status={user.status} />
                </td>
                <td className="py-gutter-md px-gutter-md text-right">
                  <div className="inline-flex items-center gap-gutter-xs">
                    <button
                      type="button"
                      aria-label={"Sửa tài khoản " + user.full_name}
                      onClick={() => onEdit(user)}
                      className="p-gutter-xs rounded-full text-light-on-surface-variant hover:bg-light-surface-container hover:text-light-primary transition-colors duration-state-change"
                    >
                      <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                        edit
                      </span>
                    </button>
                    <button
                      type="button"
                      aria-label={"Đặt lại mật khẩu " + user.full_name}
                      onClick={() => onResetPassword(user)}
                      className="p-gutter-xs rounded-full text-light-on-surface-variant hover:bg-light-surface-container hover:text-light-primary transition-colors duration-state-change"
                    >
                      <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                        key
                      </span>
                    </button>
                    <button
                      type="button"
                      aria-label={(user.status === "active" ? "Khóa tài khoản " : "Mở khóa tài khoản ") + user.full_name}
                      disabled={isSelf}
                      title={isSelf ? "Không thể tự khóa tài khoản đang đăng nhập" : undefined}
                      onClick={() => onToggleStatus(user)}
                      className="p-gutter-xs rounded-full text-light-on-surface-variant hover:bg-light-surface-container hover:text-light-primary transition-colors duration-state-change disabled:opacity-40"
                    >
                      <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                        {user.status === "active" ? "lock" : "lock_open"}
                      </span>
                    </button>
                  </div>
                </td>
              </tr>
            );
          })}
          {items.length === 0 && (
            <tr>
              <td colSpan={6} className="py-gutter-xl px-gutter-md text-center font-body text-body-md text-light-on-surface-variant">
                Không có tài khoản nào khớp bộ lọc hiện tại.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}

function StatusBadge({ status }: { status: AdminUser["status"] }) {
  const active = status === "active";
  return (
    <span
      className={
        "inline-flex items-center px-gutter-sm py-0.5 rounded-full font-label text-label-sm " +
        (active
          ? "bg-light-secondary-container text-light-on-secondary-container"
          : "bg-light-error-container text-light-on-error-container")
      }
    >
      {active ? "Hoạt động" : "Đã khóa"}
    </span>
  );
}
