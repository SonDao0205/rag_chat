import { useState } from "react";
import { MODAL_DANGER_BUTTON, MODAL_SECONDARY_BUTTON, Modal } from "../users/Modal";
import { deleteDocument, type AdminDocument } from "./api";
import { messageForDocumentError } from "./messages";

interface DeleteDocumentModalProps {
  document: AdminDocument;
  onClose: () => void;
  onDeleted: (document: AdminDocument) => void;
  onSessionError: (error: unknown) => boolean;
}

// Xác nhận xóa vĩnh viễn theo design/admin_management_modal_rag.html và G10.
export function DeleteDocumentModal({ document, onClose, onDeleted, onSessionError }: DeleteDocumentModalProps) {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleDelete() {
    if (submitting) {
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      await deleteDocument(document.doc_id);
      onDeleted(document);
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
      title="Xác nhận xóa tài liệu"
      onClose={onClose}
      footer={
        <>
          <button type="button" onClick={onClose} className={MODAL_SECONDARY_BUTTON}>
            Hủy
          </button>
          <button type="button" onClick={() => void handleDelete()} disabled={submitting} className={MODAL_DANGER_BUTTON}>
            {submitting ? "Đang xóa…" : "Xóa tài liệu"}
          </button>
        </>
      }
    >
      {error !== null && (
        <p role="alert" className="px-gutter-md py-gutter-sm rounded-DEFAULT bg-light-error-container text-light-on-error-container font-body text-body-md">
          {error}
        </p>
      )}
      <p className="font-body text-body-md text-light-on-surface">
        {"Xóa vĩnh viễn “" +
          document.title +
          "” cùng mọi phiên bản, đoạn vector và tệp gốc. Hành động này không thể hoàn tác."}
      </p>
    </Modal>
  );
}
