import { resolveFileUrl } from "../app/api/client";
import type { Citation } from "./api";

function locationText(citation: Citation): string {
  const parts: string[] = [];
  if (citation.location.section) {
    parts.push(citation.location.section);
  }
  if (citation.location.page !== undefined) {
    parts.push("trang " + citation.location.page);
  }
  return parts.join(", ");
}

// Khối "Nguồn trích dẫn". Nguồn không còn file_url (mất quyền) hiện không có
// liên kết; liên kết mở tệp qua onOpen để xử lý 404 bằng thông báo nhẹ.
export function CitationList({ citations, onOpen }: { citations: Citation[]; onOpen: (citation: Citation) => void }) {
  if (citations.length === 0) {
    return null;
  }
  return (
    <div className="pt-gutter-sm border-t border-light-outline-variant flex flex-col gap-gutter-xs">
      <span className="font-label text-label-sm text-light-on-surface-variant uppercase tracking-wider">Nguồn trích dẫn:</span>
      <ol className="flex flex-col gap-gutter-xs">
        {citations.map((citation, index) => {
          const location = locationText(citation);
          const chip =
            "inline-flex items-center gap-gutter-xs px-gutter-sm py-1 rounded-full bg-light-surface-container-low border border-light-outline-variant font-label text-label-md ";
          const content = (
            <>
              <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                description
              </span>
              <span>{"[" + (index + 1) + "] " + citation.title}</span>
            </>
          );
          return (
            <li key={citation.citation_id} className="flex flex-col gap-0.5">
              {citation.file_url !== undefined ? (
                <a
                  href={resolveFileUrl(citation.file_url)}
                  target="_blank"
                  rel="noopener noreferrer"
                  onClick={(event) => {
                    event.preventDefault();
                    onOpen(citation);
                  }}
                  className={chip + "self-start text-light-tertiary hover:bg-light-surface-container"}
                >
                  {content}
                </a>
              ) : (
                <span
                  title="Bạn không còn quyền mở tài liệu này"
                  className={chip + "self-start text-light-on-surface-variant"}
                >
                  {content}
                </span>
              )}
              <span className="px-gutter-sm font-body text-body-sm text-light-on-surface-variant">
                {"Phiên bản " +
                  citation.version +
                  " · hiệu lực " +
                  citation.effective_date +
                  (citation.expires_on !== null ? " đến " + citation.expires_on : "") +
                  (location !== "" ? " · " + location : "")}
              </span>
              <span className="px-gutter-sm font-body text-body-sm text-light-on-surface-variant italic">{"“" + citation.excerpt + "”"}</span>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
