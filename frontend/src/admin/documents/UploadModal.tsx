import { useState, type ChangeEvent, type FormEvent } from "react";
import { FIELD_INPUT, FIELD_LABEL, MODAL_PRIMARY_BUTTON, MODAL_SECONDARY_BUTTON, Modal } from "../users/Modal";
import type { Role } from "../../auth/session";
import { uploadDocument, type DocumentGroup, type UploadResult } from "./api";
import { ACCESS_ROLE_OPTIONS, MAX_UPLOAD_BYTES, parseCohorts } from "./labels";
import { messageForDocumentError } from "./messages";

interface UploadModalProps {
  groups: DocumentGroup[];
  onClose: () => void;
  onSubmitted: (result: UploadResult) => void;
  onSessionError: (error: unknown) => boolean;
}

// Modal thêm tài liệu theo design/admin_management_modal_rag.html, bổ sung role,
// metadata hợp đồng và chặn tệp trên 30 MB trước khi gửi (G9).
export function UploadModal({ groups, onClose, onSubmitted, onSessionError }: UploadModalProps) {
  const [file, setFile] = useState<File | null>(null);
  const [docId, setDocId] = useState("");
  const [version, setVersion] = useState("");
  const [title, setTitle] = useState("");
  const [issuer, setIssuer] = useState("");
  const [groupId, setGroupId] = useState(groups[0]?.group_id ?? "");
  const [accessRole, setAccessRole] = useState<Role>("student");
  const [contextEnabled, setContextEnabled] = useState(true);
  const [cohorts, setCohorts] = useState("");
  const [effectiveDate, setEffectiveDate] = useState("");
  const [expiresOn, setExpiresOn] = useState("");
  const [sourceNote, setSourceNote] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function handleFile(event: ChangeEvent<HTMLInputElement>) {
    const picked = event.target.files?.[0] ?? null;
    if (picked !== null && picked.size > MAX_UPLOAD_BYTES) {
      setFile(null);
      setError("Tệp vượt giới hạn 30 MB. Chọn tệp nhỏ hơn.");
      event.target.value = "";
      return;
    }
    setError(null);
    setFile(picked);
    if (picked !== null && title === "") {
      setTitle(picked.name.replace(/\.[^.]+$/, ""));
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) {
      return;
    }
    if (file === null) {
      setError("Chọn tệp PDF, DOCX hoặc TXT để tải lên.");
      return;
    }
    if (file.size > MAX_UPLOAD_BYTES) {
      setError("Tệp vượt giới hạn 30 MB. Chọn tệp nhỏ hơn.");
      return;
    }
    if (groupId === "") {
      setError("Chọn nhóm tài liệu. Tạo nhóm ở mục Phạm vi AI Context nếu chưa có.");
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      const result = await uploadDocument({
        file,
        doc_id: docId.trim(),
        version: version.trim(),
        title: title.trim(),
        issuer: issuer.trim(),
        group_id: groupId,
        access_role: accessRole,
        context_enabled: contextEnabled,
        cohorts: parseCohorts(cohorts),
        effective_date: effectiveDate,
        expires_on: expiresOn === "" ? null : expiresOn,
        source_note: sourceNote.trim(),
      });
      onSubmitted(result);
    } catch (caught) {
      if (!onSessionError(caught)) {
        setError(messageForDocumentError(caught));
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Modal
      wide
      title="Thêm tài liệu"
      description="Tệp được xử lý nền theo hàng chờ. Có thể đóng cửa sổ này sau khi gửi."
      onClose={onClose}
      footer={
        <>
          <button type="button" onClick={onClose} className={MODAL_SECONDARY_BUTTON}>
            Hủy
          </button>
          <button type="submit" form="upload-document-form" disabled={submitting} className={MODAL_PRIMARY_BUTTON}>
            {submitting ? "Đang tải lên…" : "Tải lên & Lập chỉ mục"}
          </button>
        </>
      }
    >
      {error !== null && (
        <p role="alert" className="px-gutter-md py-gutter-sm rounded-DEFAULT bg-light-error-container text-light-on-error-container font-body text-body-md">
          {error}
        </p>
      )}
      <form id="upload-document-form" className="flex flex-col gap-gutter-md" onSubmit={handleSubmit}>
        <label className="flex flex-col items-center justify-center gap-gutter-xs border-2 border-dashed border-light-outline-variant rounded-md p-gutter-lg cursor-pointer hover:bg-light-surface-container-low transition-colors duration-state-change">
          <span className="material-symbols-outlined text-[28px] text-light-primary" aria-hidden="true">
            upload_file
          </span>
          <span className="font-label text-label-lg text-light-on-surface">
            {file !== null ? file.name : "Chọn tệp tài liệu"}
          </span>
          <span className="font-body text-body-sm text-light-on-surface-variant">PDF có lớp văn bản, DOCX hoặc TXT, tối đa 30 MB</span>
          <input
            type="file"
            aria-label="Tệp tài liệu"
            accept=".pdf,.docx,.txt"
            onChange={handleFile}
            className="sr-only"
          />
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className={FIELD_LABEL}>Tên tài liệu</span>
          <input type="text" required value={title} onChange={(e) => setTitle(e.target.value)} className={FIELD_INPUT} />
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className={FIELD_LABEL}>Đơn vị ban hành</span>
          <input type="text" required value={issuer} onChange={(e) => setIssuer(e.target.value)} className={FIELD_INPUT} />
        </label>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-md">
          <label className="flex flex-col gap-gutter-xs">
            <span className={FIELD_LABEL}>Mã tài liệu</span>
            <input
              type="text"
              required
              value={docId}
              onChange={(e) => setDocId(e.target.value)}
              placeholder="quy-che-dao-tao"
              className={FIELD_INPUT}
            />
            <span className="font-body text-body-sm text-light-on-surface-variant">Dùng lại mã cũ để thêm phiên bản mới.</span>
          </label>
          <label className="flex flex-col gap-gutter-xs">
            <span className={FIELD_LABEL}>Phiên bản</span>
            <input
              type="text"
              required
              value={version}
              onChange={(e) => setVersion(e.target.value)}
              placeholder="2026.1"
              className={FIELD_INPUT}
            />
          </label>
        </div>

        <label className="flex flex-col gap-gutter-xs">
          <span className={FIELD_LABEL}>Nhóm tài liệu</span>
          <select value={groupId} onChange={(e) => setGroupId(e.target.value)} className={FIELD_INPUT}>
            {groups.length === 0 && <option value="">Chưa có nhóm nào</option>}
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

        <label className="flex flex-col gap-gutter-xs">
          <span className={FIELD_LABEL}>Khóa tuyển sinh áp dụng</span>
          <input
            type="text"
            value={cohorts}
            onChange={(e) => setCohorts(e.target.value)}
            placeholder="K2022, K2023"
            className={FIELD_INPUT}
          />
          <span className="font-body text-body-sm text-light-on-surface-variant">Để trống nếu áp dụng chung.</span>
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

        <label className="flex flex-col gap-gutter-xs">
          <span className={FIELD_LABEL}>Ghi chú nguồn</span>
          <textarea
            rows={2}
            value={sourceNote}
            onChange={(e) => setSourceNote(e.target.value)}
            className={FIELD_INPUT}
          />
        </label>
      </form>
    </Modal>
  );
}
