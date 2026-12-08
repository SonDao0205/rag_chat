// Biểu tượng và tên thương hiệu "RAG" theo G2, dùng chung cho các thanh bên.
export function BrandMark({ subtitle }: { subtitle: string }) {
  return (
    <div className="flex items-center gap-gutter-sm px-gutter-xs pt-gutter-xs">
      <div className="w-9 h-9 rounded-DEFAULT bg-light-primary text-light-on-primary flex items-center justify-center shrink-0">
        <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
          school
        </span>
      </div>
      <div className="min-w-0">
        <p className="font-title text-title-md text-light-on-surface leading-tight">RAG</p>
        <p className="font-body text-body-sm text-light-on-surface-variant truncate">{subtitle}</p>
      </div>
    </div>
  );
}
