import { resolveFileUrl } from "../../app/api/client";
import type { AdminDocument, JobState } from "./api";
import {
  JOB_BADGE_CLASS,
  accessRoleLabel,
  formatCohorts,
  formatOfFile,
  formatValidity,
  jobLabel,
} from "./labels";

interface DocumentsTableProps {
  items: AdminDocument[];
  jobs: Record<string, JobState>;
  onEdit: (document: AdminDocument) => void;
  onDelete: (document: AdminDocument) => void;
  onVersions: (document: AdminDocument) => void;
}

const HEAD = "py-gutter-sm px-gutter-md font-label text-label-md text-light-on-surface-variant";
const ICON_BUTTON =
  "p-gutter-xs rounded-full text-light-on-surface-variant hover:bg-light-surface-container hover:text-light-primary transition-colors duration-state-change";

// Bảng "Kho tài liệu" theo design/admin_management_rag.html, thêm các cột role,
// phạm vi khóa, hiệu lực, trạng thái nạp và lịch sử phiên bản theo G6–G9.
export function DocumentsTable({ items, jobs, onEdit, onDelete, onVersions }: DocumentsTableProps) {
  return (
    <div className="bg-light-surface-container-lowest border border-light-outline-variant rounded-md overflow-x-auto">
      <table className="w-full text-left border-collapse">
        <thead className="bg-light-surface-container-low border-b border-light-outline-variant">
          <tr>
            <th scope="col" className={HEAD}>Tên tài liệu</th>
            <th scope="col" className={HEAD}>Nhóm tài liệu</th>
            <th scope="col" className={HEAD}>Định dạng</th>
            <th scope="col" className={HEAD}>Quyền đọc</th>
            <th scope="col" className={HEAD}>Phạm vi khóa</th>
            <th scope="col" className={HEAD}>Hiệu lực</th>
            <th scope="col" className={HEAD}>AI Context</th>
            <th scope="col" className={HEAD}>Trạng thái nạp</th>
            <th scope="col" className={HEAD + " text-right"}>Thao tác</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-light-outline-variant">
          {items.map((document) => {
            const version = document.current_version;
            const job =
              document.latest_job !== null ? (jobs[document.latest_job.job_id] ?? document.latest_job) : null;
            return (
              <tr key={document.doc_id} className="hover:bg-light-surface-container-low transition-colors duration-state-change">
                <td className="py-gutter-md px-gutter-md">
                  <div className="flex flex-col gap-gutter-xs">
                    <span className="font-label text-label-lg text-light-on-surface">{document.title}</span>
                    <span className="font-mono text-mono-md text-light-on-surface-variant">
                      {document.doc_id}
                      {version !== null && " · v" + version.version}
                    </span>
                  </div>
                </td>
                <td className="py-gutter-md px-gutter-md font-body text-body-md text-light-on-surface-variant">
                  {document.group_name}
                </td>
                <td className="py-gutter-md px-gutter-md font-mono text-mono-md text-light-on-surface-variant">
                  {formatOfFile(version?.file_url)}
                </td>
                <td className="py-gutter-md px-gutter-md font-body text-body-md text-light-on-surface-variant">
                  {accessRoleLabel(document.access_role)}
                </td>
                <td className="py-gutter-md px-gutter-md font-body text-body-md text-light-on-surface-variant">
                  {version !== null ? formatCohorts(version.cohorts) : "—"}
                </td>
                <td className="py-gutter-md px-gutter-md font-mono text-mono-md text-light-on-surface-variant whitespace-nowrap">
                  {version !== null ? formatValidity(version.effective_date, version.expires_on) : "—"}
                </td>
                <td className="py-gutter-md px-gutter-md">
                  <ContextBadge document={document} />
                </td>
                <td className="py-gutter-md px-gutter-md">
                  {job !== null ? (
                    <span
                      className={
                        "inline-flex items-center px-gutter-sm py-0.5 rounded-full font-label text-label-sm " +
                        JOB_BADGE_CLASS[job.status]
                      }
                    >
                      {jobLabel(job.status, job.queue_position)}
                    </span>
                  ) : (
                    <span className="font-body text-body-sm text-light-on-surface-variant">—</span>
                  )}
                </td>
                <td className="py-gutter-md px-gutter-md text-right">
                  <div className="inline-flex items-center gap-gutter-xs">
                    {version !== null && (
                      <a
                        href={resolveFileUrl(version.file_url)}
                        target="_blank"
                        rel="noopener noreferrer"
                        aria-label={"Mở tệp " + document.title}
                        className={ICON_BUTTON}
                      >
                        <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                          open_in_new
                        </span>
                      </a>
                    )}
                    <button
                      type="button"
                      aria-label={"Lịch sử phiên bản " + document.title}
                      onClick={() => onVersions(document)}
                      className={ICON_BUTTON}
                    >
                      <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                        history
                      </span>
                    </button>
                    <button
                      type="button"
                      aria-label={"Sửa tài liệu " + document.title}
                      onClick={() => onEdit(document)}
                      className={ICON_BUTTON}
                    >
                      <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                        edit
                      </span>
                    </button>
                    <button
                      type="button"
                      aria-label={"Xóa tài liệu " + document.title}
                      onClick={() => onDelete(document)}
                      className="p-gutter-xs rounded-full text-light-on-surface-variant hover:bg-light-error-container hover:text-light-on-error-container transition-colors duration-state-change"
                    >
                      <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                        delete
                      </span>
                    </button>
                  </div>
                </td>
              </tr>
            );
          })}
          {items.length === 0 && (
            <tr>
              <td colSpan={9} className="py-gutter-xl px-gutter-md text-center font-body text-body-md text-light-on-surface-variant">
                Không có tài liệu nào khớp bộ lọc hiện tại.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}

// Tài liệu làm context khi nhóm bật và tài liệu bật (G8).
function ContextBadge({ document }: { document: AdminDocument }) {
  const on = document.context_enabled && document.group_context_enabled;
  const label = on ? "Đang bật" : document.context_enabled ? "Nhóm đang tắt" : "Đã tắt";
  return (
    <span
      className={
        "inline-flex items-center px-gutter-sm py-0.5 rounded-full font-label text-label-sm " +
        (on
          ? "bg-light-secondary-container text-light-on-secondary-container"
          : "bg-light-surface-container-high text-light-on-surface-variant")
      }
    >
      {label}
    </span>
  );
}
