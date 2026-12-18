import { useRef, useState, type ChangeEvent, type FormEvent } from "react";
import { importUsers, type ImportResult } from "./api";
import { messageForAdminError } from "./messages";
import { MODAL_PRIMARY_BUTTON, MODAL_SECONDARY_BUTTON, Modal } from "./Modal";

interface ImportUsersModalProps {
  onClose: () => void;
  onImported: (notice: string) => void;
  onSessionError: (error: unknown) => boolean;
}

// Nhập tài khoản theo lô chưa có trong thiết kế, dựng bằng modal cùng kiểu
// theo P1-C.3. Kết quả hiển thị theo từng dòng, mật khẩu tạm chỉ trả một lần.
export function ImportUsersModal({ onClose, onImported, onSessionError }: ImportUsersModalProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ImportResult | null>(null);

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    setResult(null);
    setError(null);
    setFile(event.target.files?.[0] ?? null);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting || file === null) {
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      const imported = await importUsers(file);
      setResult(imported);
      if (imported.summary.created > 0) {
        onImported("Đã nhập " + imported.summary.created + " tài khoản mới từ tệp CSV.");
      }
    } catch (caught) {
      if (!onSessionError(caught)) {
        setError(messageForAdminError(caught));
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Modal
      title="Nhập tài khoản theo lô"
      description="Tải lên tệp CSV có cột họ tên, email, vai trò và khóa tuyển sinh."
      onClose={onClose}
      wide
      footer={
        result !== null ? (
          <button type="button" onClick={onClose} className={MODAL_PRIMARY_BUTTON}>
            Đóng
          </button>
        ) : (
          <>
            <button type="button" onClick={onClose} className={MODAL_SECONDARY_BUTTON}>
              Hủy
            </button>
            <button
              type="submit"
              form="import-users-form"
              disabled={submitting || file === null}
              className={MODAL_PRIMARY_BUTTON}
            >
              {submitting ? "Đang nhập…" : "Nhập từ tệp"}
            </button>
          </>
        )
      }
    >
      {error !== null && (
        <p role="alert" className="px-gutter-md py-gutter-sm rounded-DEFAULT bg-light-error-container text-light-on-error-container font-body text-body-md">
          {error}
        </p>
      )}

      {result === null ? (
        <form id="import-users-form" className="flex flex-col gap-gutter-md" onSubmit={handleSubmit}>
          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-on-surface">Tệp CSV</span>
            <input
              ref={fileInputRef}
              type="file"
              accept=".csv,text/csv"
              onChange={handleFileChange}
              className="font-body text-body-md text-light-on-surface file:mr-gutter-md file:px-gutter-md file:py-gutter-xs file:rounded-full file:border-0 file:bg-light-surface-container file:text-light-on-surface"
            />
          </label>
          <p className="font-body text-body-sm text-light-on-surface-variant">
            Mỗi dòng được xử lý độc lập. Dòng trùng hoặc sai cấu trúc được báo riêng, các dòng hợp lệ vẫn được tạo.
          </p>
        </form>
      ) : (
        <ImportResultView result={result} />
      )}
    </Modal>
  );
}

function ImportResultView({ result }: { result: ImportResult }) {
  return (
    <div className="flex flex-col gap-gutter-md">
      <p className="font-body text-body-md text-light-on-surface">
        Tổng {result.summary.total} dòng: {result.summary.created} tạo mới, {result.summary.duplicate} trùng,{" "}
        {result.summary.errors} lỗi.
      </p>
      <div className="border border-light-outline-variant rounded-md overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead className="bg-light-surface-container-low border-b border-light-outline-variant">
            <tr>
              <th scope="col" className="py-gutter-sm px-gutter-md font-label text-label-md text-light-on-surface-variant">
                Dòng
              </th>
              <th scope="col" className="py-gutter-sm px-gutter-md font-label text-label-md text-light-on-surface-variant">
                Email
              </th>
              <th scope="col" className="py-gutter-sm px-gutter-md font-label text-label-md text-light-on-surface-variant">
                Kết quả
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-light-outline-variant">
            {result.results.map((row) => (
              <tr key={row.row + "-" + row.email}>
                <td className="py-gutter-sm px-gutter-md font-mono text-mono-md text-light-on-surface-variant tabular-nums">
                  {row.row}
                </td>
                <td className="py-gutter-sm px-gutter-md font-mono text-mono-md text-light-on-surface-variant">
                  {row.email === "" ? "—" : row.email}
                </td>
                <td className="py-gutter-sm px-gutter-md">
                  <ImportRowStatus row={row} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function ImportRowStatus({ row }: { row: ImportResult["results"][number] }) {
  if (row.status === "created") {
    return (
      <div className="flex flex-col gap-gutter-xs">
        <span className="inline-flex w-fit items-center px-gutter-sm py-0.5 rounded-full bg-light-secondary-container text-light-on-secondary-container font-label text-label-sm">
          Đã tạo
        </span>
        {row.temporary_password !== undefined && (
          <span className="font-mono text-mono-md text-light-on-surface break-all">{row.temporary_password}</span>
        )}
      </div>
    );
  }
  const label = row.status === "duplicate" ? "Trùng tài khoản" : "Lỗi";
  const palette =
    row.status === "duplicate"
      ? "bg-light-surface-container text-light-on-surface"
      : "bg-light-error-container text-light-on-error-container";
  return (
    <div className="flex flex-col gap-gutter-xs">
      <span className={"inline-flex w-fit items-center px-gutter-sm py-0.5 rounded-full font-label text-label-sm " + palette}>
        {label}
      </span>
      {row.error !== undefined && (
        <span className="font-body text-body-sm text-light-on-surface-variant">{row.error.message}</span>
      )}
    </div>
  );
}
