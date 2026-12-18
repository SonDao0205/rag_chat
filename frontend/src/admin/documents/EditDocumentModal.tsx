import { useState, type FormEvent } from "react";
import { FIELD_INPUT, FIELD_LABEL, MODAL_PRIMARY_BUTTON, MODAL_SECONDARY_BUTTON, Modal } from "../users/Modal";
import type { Role } from "../../auth/session";
import {
  updateDocument,
  updateVersion,
  type AdminDocument,
  type DocumentGroup,
} from "./api";
import { ACCESS_ROLE_OPTIONS, formatCohorts, parseCohorts } from "./labels";
import { messageForDocumentError } from "./messages";

interface EditDocumentModalProps {
  document: AdminDocument;
  groups: DocumentGroup[];
  onClose: () => void;
  onUpdated: () => void;
  onSessionError: (error: unknown) => boolean;
}

// Modal sửa thông tin tài liệu theo design/admin_management_modal_rag.html:
// nhóm, role và AI Context của tài liệu, cùng metadata của phiên bản hiện hành.
export function EditDocumentModal({ document, groups, onClose, onUpdated, onSessionError }: EditDocumentModalProps) {
  const version = document.current_version;
  const [groupId, setGroupId] = useState(document.group_id);
  const [accessRole, setAccessRole] = useState<Role>(document.access_role);
  const [contextEnabled, setContextEnabled] = useState(document.context_enabled);
  const [title, setTitle] = useState(document.title);
  const [cohorts, setCohorts] = useState(version?.cohorts.join(", ") ?? "");
  const [effectiveDate, setEffectiveDate] = useState(version?.effective_date ?? "");
  const [expiresOn, setExpiresOn] = useState(version?.expires_on ?? "");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) {
      return;
    }
    setError(null);
    const documentChanged =
      groupId !== document.group_id ||
      accessRole !== document.access_role ||
      contextEnabled !== document.context_enabled;
    const nextCohorts = parseCohorts(cohorts);
    const nextExpires = expiresOn === "" ? null : expiresOn;
    const versionChanged =
      version !== null &&
      (title.trim() !== document.title ||
        nextCohorts.join(",") !== version.cohorts.join(",") ||
        effectiveDate !== version.effective_date ||
        nextExpires !== version.expires_on);
    if (!documentChanged && !versionChanged) {
      onClose();
      return;
    }
    setSubmitting(true);
    try {
      if (documentChanged) {
        await updateDocument(document.doc_id, {
          group_id: groupId,
          access_role: accessRole,
          context_enabled: contextEnabled,
        });
      }
      if (versionChanged && version !== null) {
        await updateVersion(document.doc_id, version.version, {
          title: title.trim(),
          cohorts: nextCohorts,
          effective_date: effectiveDate,
          expires_on: nextExpires,
        });
      }
      onUpdated();
    } catch (caught) {
      if (!onSessionError(caught)) {
        setError(messageForDocumentError(caught));
        // Phần đã lưu thành công vẫn có hiệu lực nên làm mới danh sách nền.
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Modal
      wide
      title="Sửa thông tin tài liệu"
      description={document.doc_id + (version !== null ? " · phiên bản " + version.version : "")}
      onClose={onClose}
      footer={
        <>
          <button type="button" onClick={onClose} className={MODAL_SECONDARY_BUTTON}>
            Hủy
          </button>
          <button type="submit" form="edit-document-form" disabled={submitting} className={MODAL_PRIMARY_BUTTON}>
            {submitting ? "Đang cập nhật…" : "Cập nhật"}
          </button>
        </>
      }
    >
      {error !== null && (
        <p role="alert" className="px-gutter-md py-gutter-sm rounded-DEFAULT bg-light-error-container text-light-on-error-container font-body text-body-md">
          {error}
        </p>
      )}
      <form id="edit-document-form" className="flex flex-col gap-gutter-md" onSubmit={handleSubmit}>
        {version !== null && (
          <label className="flex flex-col gap-gutter-xs">
            <span className={FIELD_LABEL}>Tên tài liệu</span>
            <input type="text" required value={title} onChange={(e) => setTitle(e.target.value)} className={FIELD_INPUT} />
          </label>
        )}

        <label className="flex flex-col gap-gutter-xs">
          <span className={FIELD_LABEL}>Nhóm tài liệu</span>
          <select value={groupId} onChange={(e) => setGroupId(e.target.value)} className={FIELD_INPUT}>
            {groups.map((group) => (
              <option key={group.group_id} value={group.group_id}>
                {group.name}
              </option>
            ))}
          </select>
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className={FIELD_LABEL}>Ai được đọc tài liệu</span>
          <select value={accessRole} onChange={(e) => setAccessRole(e.target.value as Role)} className={FIELD_INPUT}>
            {ACCESS_ROLE_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>

        <label className="flex items-center gap-gutter-sm">
          <input
            type="checkbox"
            checked={contextEnabled}
            onChange={(e) => setContextEnabled(e.target.checked)}
            className="rounded-DEFAULT border-light-outline-variant text-light-primary focus:ring-light-primary"
          />
          <span className="font-body text-body-md text-light-on-surface">Cho phép dùng làm AI Context</span>
        </label>

        {version !== null && (
          <>
            <label className="flex flex-col gap-gutter-xs">
              <span className={FIELD_LABEL}>Khóa tuyển sinh áp dụng</span>
              <input
                type="text"
                value={cohorts}
                onChange={(e) => setCohorts(e.target.value)}
                placeholder="K2022, K2023"
                className={FIELD_INPUT}
              />
              <span className="font-body text-body-sm text-light-on-surface-variant">
                {"Để trống nếu áp dụng chung. Hiện tại: " + formatCohorts(version.cohorts) + "."}
              </span>
            </label>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-md">
              <label className="flex flex-col gap-gutter-xs">
                <span className={FIELD_LABEL}>Ngày hiệu lực</span>
                <input type="date" required value={effectiveDate} onChange={(e) => setEffectiveDate(e.target.value)} className={FIELD_INPUT} />
              </label>
              <label className="flex flex-col gap-gutter-xs">
                <span className={FIELD_LABEL}>Ngày hết hiệu lực</span>
                <input type="date" value={expiresOn} onChange={(e) => setExpiresOn(e.target.value)} className={FIELD_INPUT} />
              </label>
            </div>
          </>
        )}
      </form>
    </Modal>
  );
}
