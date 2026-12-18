import type { StatsResponse } from "./api";

interface StatsCardsProps {
  stats: StatsResponse | null;
  loading: boolean;
  error: string | null;
}

// Bốn thẻ thống kê tài khoản theo design/admin_management_user_set_role.html,
// lấy số từ GET /admin/stats (admin.stats 1.0.0).
export function StatsCards({ stats, loading, error }: StatsCardsProps) {
  const accounts = stats?.accounts;
  return (
    <section aria-label="Thống kê tài khoản" className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-gutter-md items-stretch">
      <StatCard
        label="Tổng tài khoản"
        icon="group"
        value={accounts?.total}
        detail={
          accounts
            ? accounts.by_status.active + " hoạt động · " + accounts.by_status.locked + " đã khóa"
            : undefined
        }
        loading={loading}
        error={error}
      />
      <StatCard
        label="Sinh viên"
        icon="backpack"
        iconClass="text-light-tertiary"
        value={accounts?.by_role.student}
        detail="Dùng tài liệu dành cho Sinh viên"
        loading={loading}
        error={error}
      />
      <StatCard
        label="Giảng viên"
        icon="co_present"
        value={accounts?.by_role.lecturer}
        detail="Gồm tài liệu Sinh viên và Giảng viên"
        loading={loading}
        error={error}
      />
      <StatCard
        label="Quản trị viên"
        icon="admin_panel_settings"
        iconClass="text-light-tertiary"
        value={accounts?.by_role.admin}
        detail="Toàn quyền kho tài liệu"
        loading={loading}
        error={error}
      />
    </section>
  );
}

interface StatCardProps {
  label: string;
  icon: string;
  iconClass?: string;
  value: number | undefined;
  detail?: string;
  loading: boolean;
  error: string | null;
}

function StatCard({ label, icon, iconClass, value, detail, loading, error }: StatCardProps) {
  return (
    <article className="h-full bg-light-surface-container-lowest border border-light-outline-variant rounded-md p-gutter-lg flex flex-col justify-between gap-gutter-sm">
      <header className="flex items-center justify-between gap-gutter-sm">
        <h2 className="font-label text-label-lg text-light-on-surface-variant">{label}</h2>
        <span className={"material-symbols-outlined text-[20px] " + (iconClass ?? "text-light-primary")} aria-hidden="true">
          {icon}
        </span>
      </header>
      <div>
        <p className="font-headline text-headline-lg text-light-on-surface tabular-nums">
          {loading ? "—" : value !== undefined ? value.toLocaleString("vi-VN") : "—"}
        </p>
        <p className="font-body text-body-sm text-light-on-surface-variant mt-gutter-xs text-balance">
          {error !== null ? "Không tải được số liệu thống kê." : (detail ?? "Đang cập nhật")}
        </p>
      </div>
    </article>
  );
}
