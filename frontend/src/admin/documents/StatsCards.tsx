import type { StatsResponse } from "./api";

interface StatsCardsProps {
  stats: StatsResponse | null;
  loading: boolean;
  error: string | null;
}

// Bốn thẻ thống kê kho tài liệu theo design/admin_management_rag.html, lấy số
// từ GET /admin/stats (admin.stats 1.0.0, khối documents và daily).
export function StatsCards({ stats, loading, error }: StatsCardsProps) {
  const documents = stats?.documents;
  const lastDay = stats?.daily.items[stats.daily.items.length - 1];
  return (
    <section aria-label="Thống kê kho tài liệu" className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-gutter-md items-stretch">
      <StatCard
        label="Tổng tài liệu"
        icon="description"
        value={documents?.total}
        detail={
          documents
            ? documents.by_format.pdf + " PDF · " + documents.by_format.docx + " DOCX · " + documents.by_format.txt + " TXT"
            : undefined
        }
        loading={loading}
        error={error}
      />
      <StatCard
        label="Đoạn Vector"
        icon="database"
        iconClass="text-light-tertiary"
        value={documents?.chunks}
        detail={documents ? Math.round(documents.indexed_ratio * 100) + "% đã lập chỉ mục" : undefined}
        loading={loading}
        error={error}
      />
      <StatCard
        label="Lượt hỏi hôm nay"
        icon="forum"
        value={lastDay?.questions}
        detail="Theo ngày Việt Nam"
        loading={loading}
        error={error}
      />
      <StatCard
        label="Tài liệu Context"
        icon="hub"
        iconClass="text-light-tertiary"
        text={documents ? documents.context_documents + " / " + documents.total : undefined}
        detail={documents ? documents.context_groups + " nhóm đang bật" : undefined}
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
  value?: number | undefined;
  text?: string | undefined;
  detail?: string | undefined;
  loading: boolean;
  error: string | null;
}

function StatCard({ label, icon, iconClass, value, text, detail, loading, error }: StatCardProps) {
  const shown = text ?? (value !== undefined ? value.toLocaleString("vi-VN") : "—");
  return (
    <article className="h-full bg-light-surface-container-lowest border border-light-outline-variant rounded-md p-gutter-lg flex flex-col justify-between gap-gutter-sm">
      <header className="flex items-center justify-between gap-gutter-sm">
        <h2 className="font-label text-label-lg text-light-on-surface-variant">{label}</h2>
        <span className={"material-symbols-outlined text-[20px] " + (iconClass ?? "text-light-primary")} aria-hidden="true">
          {icon}
        </span>
      </header>
      <div>
        <p className="font-headline text-headline-lg text-light-on-surface tabular-nums">{loading ? "—" : shown}</p>
        <p className="font-body text-body-sm text-light-on-surface-variant mt-gutter-xs text-balance">
          {error !== null ? "Không tải được số liệu thống kê." : (detail ?? "Đang cập nhật")}
        </p>
      </div>
    </article>
  );
}
