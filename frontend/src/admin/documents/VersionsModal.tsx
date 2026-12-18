import { useEffect, useState } from "react";
import { resolveFileUrl } from "../../app/api/client";
import { MODAL_SECONDARY_BUTTON, Modal } from "../users/Modal";
import { listVersions, type AdminDocument, type VersionsResponse } from "./api";
import { formatCohorts, formatValidity } from "./labels";
import { messageForDocumentError } from "./messages";

interface VersionsModalProps {
  document: AdminDocument;
  onClose: () => void;
  onSessionError: (error: unknown) => boolean;
}

// Lịch sử phiên bản chưa có trong thiết kế nên dựng bằng danh sách trong modal
// cùng kiểu: hiệu lực, phạm vi khóa, trạng thái công bố, khả năng truy xuất.
export function VersionsModal({ document, onClose, onSessionError }: VersionsModalProps) {
  const [data, setData] = useState<VersionsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    listVersions(document.doc_id)
      .then((result) => {
        if (!cancelled) {
          setData(result);
        }
      })
      .catch((caught: unknown) => {
        if (!cancelled && !onSessionError(caught)) {
          setError(messageForDocumentError(caught));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [document.doc_id, onSessionError]);

  return (
    <Modal
      wide
      title="Lịch sử phiên bản"
      description={document.title}
      onClose={onClose}
      footer={
        <button type="button" onClick={onClose} className={MODAL_SECONDARY_BUTTON}>
          Đóng
        </button>
      }
    >
      {error !== null && (
        <p role="alert" className="px-gutter-md py-gutter-sm rounded-DEFAULT bg-light-error-container text-light-on-error-container font-body text-body-md">
          {error}
        </p>
      )}
      {error === null && data === null && (
        <p className="font-body text-body-md text-light-on-surface-variant">Đang tải lịch sử phiên bản…</p>
      )}
      {data !== null && (
        <ul aria-label="Các phiên bản" className="flex flex-col divide-y divide-light-outline-variant border border-light-outline-variant rounded-md">
          {data.items.map((item) => (
            <li key={item.version_id} className="flex flex-col gap-gutter-xs p-gutter-md">
              <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
                <span className="font-label text-label-lg text-light-on-surface">{"Phiên bản " + item.version}</span>
                <span className="flex flex-wrap items-center gap-gutter-xs">
                  <span className="inline-flex px-gutter-sm py-0.5 rounded-full font-label text-label-sm bg-light-surface-container-high text-light-on-surface-variant">
                    {item.publish_status === "published" ? "Đã công bố" : item.publish_status}
                  </span>
                  <span
                    className={
                      "inline-flex px-gutter-sm py-0.5 rounded-full font-label text-label-sm " +
                      (item.retrievable
                        ? "bg-light-secondary-container text-light-on-secondary-container"
                        : "bg-light-surface-container-high text-light-on-surface-variant")
                    }
                  >
                    {item.retrievable ? "Đang truy xuất" : "Không truy xuất"}
                  </span>
                </span>
              </div>
              <p className="font-mono text-mono-md text-light-on-surface-variant">
                {formatValidity(item.effective_date, item.expires_on)}
              </p>
              <p className="font-body text-body-sm text-light-on-surface-variant">
                {"Phạm vi khóa: " + formatCohorts(item.cohorts)}
              </p>
              <a
                href={resolveFileUrl(item.file_url)}
                target="_blank"
                rel="noopener noreferrer"
                className="font-label text-label-md text-light-primary hover:underline w-fit"
              >
                {"Mở tệp phiên bản " + item.version}
              </a>
            </li>
          ))}
        </ul>
      )}
    </Modal>
  );
}
