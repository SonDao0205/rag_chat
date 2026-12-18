import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiError } from "../../app/api/errors";
import { useHandleSessionError } from "../../auth/useHandleSessionError";
import {
  fetchStats,
  getJob,
  listDocuments,
  listGroups,
  type AdminDocument,
  type DocumentGroup,
  type JobState,
  type StatsResponse,
  type UploadResult,
} from "./api";
import { ContextScopeModal } from "./ContextScopeModal";
import { DeleteDocumentModal } from "./DeleteDocumentModal";
import { DocumentsTable } from "./DocumentsTable";
import { EditDocumentModal } from "./EditDocumentModal";
import { messageForDocumentError } from "./messages";
import { StatsCards } from "./StatsCards";
import { UploadModal } from "./UploadModal";
import { VersionsModal } from "./VersionsModal";

type ActiveModal =
  | { kind: "upload" }
  | { kind: "context" }
  | { kind: "edit"; document: AdminDocument }
  | { kind: "delete"; document: AdminDocument }
  | { kind: "versions"; document: AdminDocument }
  | null;

interface DocumentsPageProps {
  // Chu kỳ hỏi trạng thái tác vụ nạp, mili giây.
  pollIntervalMs?: number;
}

const DEFAULT_POLL_INTERVAL_MS = 3000;

function isActive(status: JobState["status"]): boolean {
  return status === "queued" || status === "processing";
}

// Màn quản trị kho tài liệu theo design/admin_management_rag.html.
// GET /documents chưa có tham số q nên ô tìm lọc phía client trên danh sách đã tải.
export function DocumentsPage({ pollIntervalMs = DEFAULT_POLL_INTERVAL_MS }: DocumentsPageProps) {
  const handleSessionError = useHandleSessionError();
  const [documents, setDocuments] = useState<AdminDocument[]>([]);
  const [total, setTotal] = useState(0);
  const [groups, setGroups] = useState<DocumentGroup[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [activeModal, setActiveModal] = useState<ActiveModal>(null);
  const [jobs, setJobs] = useState<Record<string, JobState>>({});

  const [stats, setStats] = useState<StatsResponse | null>(null);
  const [statsLoading, setStatsLoading] = useState(true);
  const [statsError, setStatsError] = useState<string | null>(null);

  const loadDocuments = useCallback(async () => {
    try {
      const page = await listDocuments();
      setDocuments(page.items);
      setTotal(page.total);
      setLoadError(null);
    } catch (caught) {
      if (!handleSessionError(caught)) {
        setLoadError(messageForDocumentError(caught));
      }
    } finally {
      setLoading(false);
    }
  }, [handleSessionError]);

  const loadGroups = useCallback(async () => {
    try {
      setGroups(await listGroups());
    } catch (caught) {
      if (!handleSessionError(caught)) {
        setLoadError(messageForDocumentError(caught));
      }
    }
  }, [handleSessionError]);

  const loadStats = useCallback(async () => {
    setStatsError(null);
    try {
      setStats(await fetchStats());
    } catch (caught) {
      if (!handleSessionError(caught)) {
        setStatsError(messageForDocumentError(caught));
      }
    } finally {
      setStatsLoading(false);
    }
  }, [handleSessionError]);

  useEffect(() => {
    void loadDocuments();
    void loadGroups();
    void loadStats();
  }, [loadDocuments, loadGroups, loadStats]);

  const refreshAll = useCallback(() => {
    void loadDocuments();
    void loadGroups();
    void loadStats();
  }, [loadDocuments, loadGroups, loadStats]);

  // Tác vụ cần hỏi tiếp: job mới nhất của từng tài liệu và job vừa gửi lên, còn queued/processing.
  const activeJobIds = useMemo(() => {
    const ids = new Set<string>();
    for (const document of documents) {
      const latest = document.latest_job;
      if (latest !== null) {
        const known = jobs[latest.job_id];
        if (isActive(known?.status ?? latest.status)) {
          ids.add(latest.job_id);
        }
      }
    }
    for (const job of Object.values(jobs)) {
      if (isActive(job.status)) {
        ids.add(job.job_id);
      }
    }
    return [...ids].sort();
  }, [documents, jobs]);
  const pollKey = activeJobIds.join("|");

  useEffect(() => {
    if (pollKey === "") {
      return;
    }
    const ids = pollKey.split("|");
    let cancelled = false;
    const timer = setInterval(() => {
      for (const id of ids) {
        getJob(id)
          .then((job) => {
            if (cancelled) {
              return;
            }
            setJobs((current) => ({ ...current, [id]: job }));
            if (job.status === "ready") {
              setNotice("Tài liệu " + job.doc_id + " phiên bản " + job.version + " đã lập chỉ mục xong.");
              refreshAll();
            } else if (job.status === "failed") {
              setNotice(
                "Nạp tài liệu " +
                  job.doc_id +
                  " thất bại: " +
                  (job.error?.message ?? "Không rõ nguyên nhân.") +
                  " Kiểm tra tệp rồi tải lên lại.",
              );
              refreshAll();
            }
          })
          .catch((caught: unknown) => {
            if (cancelled || handleSessionError(caught)) {
              return;
            }
            const message = messageForDocumentError(caught);
            const stop = caught instanceof ApiError && caught.kind === "http";
            if (stop) {
              setJobs((current) => ({
                ...current,
                [id]: {
                  job_id: id,
                  status: "failed",
                  queue_position: null,
                  doc_id: current[id]?.doc_id ?? "",
                  version: current[id]?.version ?? "",
                  error: { code: caught.code, message },
                },
              }));
              setNotice("Không theo dõi được tác vụ nạp " + id + ": " + message);
            }
          });
      }
    }, pollIntervalMs);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [pollKey, pollIntervalMs, handleSessionError, refreshAll]);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (needle === "") {
      return documents;
    }
    return documents.filter(
      (document) =>
        document.title.toLowerCase().includes(needle) ||
        document.doc_id.toLowerCase().includes(needle) ||
        document.group_name.toLowerCase().includes(needle),
    );
  }, [documents, query]);

  const closeModal = useCallback(() => setActiveModal(null), []);

  function handleSubmitted(result: UploadResult) {
    closeModal();
    setJobs((current) => ({ ...current, [result.job_id]: result }));
    if (result.status === "ready") {
      setNotice("Nội dung tệp này đã được nạp trước đó, không cần xử lý lại.");
    } else if (result.status === "processing") {
      setNotice("Tệp này đang được xử lý. Trạng thái sẽ tự cập nhật.");
    } else {
      const position = result.queue_position !== null ? " Vị trí trong hàng chờ: " + result.queue_position + "." : "";
      setNotice("Đã nhận tệp, đang chờ lập chỉ mục." + position);
    }
    refreshAll();
  }

  function handleUpdated() {
    closeModal();
    setNotice("Đã cập nhật thông tin tài liệu.");
    refreshAll();
  }

  function handleDeleted(document: AdminDocument) {
    closeModal();
    setNotice("Đã xóa tài liệu " + document.title + ".");
    refreshAll();
  }

  return (
    <div className="flex flex-col gap-gutter-xl">
      <header className="flex flex-wrap items-center justify-between gap-gutter-md">
        <div>
          <h1 className="font-headline text-headline-lg text-light-on-surface">Tổng quan &amp; Kho tài liệu</h1>
          <p className="font-body text-body-md text-light-on-surface-variant mt-gutter-xs">
            Tải lên, phân quyền đọc và điều khiển phạm vi AI Context cho tài liệu nội bộ.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-gutter-sm">
          <button
            type="button"
            onClick={() => setActiveModal({ kind: "context" })}
            className="inline-flex items-center justify-center gap-gutter-sm px-gutter-lg py-gutter-sm rounded-full bg-light-surface-container-lowest text-light-primary border border-light-outline-variant font-label text-label-lg hover:bg-light-surface-container-low transition-colors duration-state-change"
          >
            <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
              tune
            </span>
            <span>Phạm vi AI Context</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveModal({ kind: "upload" })}
            className="inline-flex items-center justify-center gap-gutter-sm px-gutter-lg py-gutter-sm rounded-full bg-light-primary text-light-on-primary font-label text-label-lg hover:bg-light-primary-container transition-colors duration-state-change"
          >
            <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
              add
            </span>
            <span>Thêm tài liệu</span>
          </button>
        </div>
      </header>

      {notice !== null && (
        <p
          role="status"
          className="px-gutter-md py-gutter-sm rounded-DEFAULT bg-light-secondary-container text-light-on-secondary-container font-body text-body-md"
        >
          {notice}
        </p>
      )}

      {loadError !== null && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-gutter-sm px-gutter-md py-gutter-sm rounded-DEFAULT bg-light-error-container text-light-on-error-container font-body text-body-md"
        >
          <span>{loadError}</span>
          <button
            type="button"
            onClick={refreshAll}
            className="px-gutter-md py-gutter-xs rounded-full bg-light-surface-container-lowest text-light-on-surface font-label text-label-md"
          >
            Tải lại
          </button>
        </div>
      )}

      <StatsCards stats={stats} loading={statsLoading} error={statsError} />

      <section aria-label="Kho tài liệu" className="flex flex-col gap-gutter-md">
        <div className="flex flex-wrap items-center justify-between gap-gutter-md">
          <div className="flex items-baseline gap-gutter-sm">
            <h2 className="font-headline text-headline-md text-light-on-surface">Kho tài liệu</h2>
            {!loading && (
              <span className="font-mono text-mono-md text-light-on-surface-variant tabular-nums">{total} tài liệu</span>
            )}
          </div>
          <label className="relative flex items-center">
            <span className="sr-only">Tìm tên tệp hoặc nhóm</span>
            <span
              className="material-symbols-outlined text-light-on-surface-variant text-[18px] absolute left-gutter-md pointer-events-none"
              aria-hidden="true"
            >
              search
            </span>
            <input
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Tìm tên tệp hoặc nhóm..."
              className="rounded-full bg-light-surface-container-lowest border border-light-outline-variant pl-10 pr-gutter-md py-gutter-xs font-body text-body-md text-light-on-surface placeholder:text-light-on-surface-variant focus:border-light-primary focus:ring-1 focus:ring-light-primary"
            />
          </label>
        </div>

        {loading ? (
          <p className="font-body text-body-md text-light-on-surface-variant">Đang tải kho tài liệu…</p>
        ) : (
          <DocumentsTable
            items={filtered}
            jobs={jobs}
            onEdit={(document) => setActiveModal({ kind: "edit", document })}
            onDelete={(document) => setActiveModal({ kind: "delete", document })}
            onVersions={(document) => setActiveModal({ kind: "versions", document })}
          />
        )}
      </section>

      {activeModal?.kind === "upload" && (
        <UploadModal
          groups={groups}
          onClose={closeModal}
          onSubmitted={handleSubmitted}
          onSessionError={handleSessionError}
        />
      )}
      {activeModal?.kind === "context" && (
        <ContextScopeModal
          groups={groups}
          onClose={closeModal}
          onChanged={refreshAll}
          onGroupsChange={setGroups}
          onSessionError={handleSessionError}
        />
      )}
      {activeModal?.kind === "edit" && (
        <EditDocumentModal
          document={activeModal.document}
          groups={groups}
          onClose={closeModal}
          onUpdated={handleUpdated}
          onSessionError={handleSessionError}
        />
      )}
      {activeModal?.kind === "delete" && (
        <DeleteDocumentModal
          document={activeModal.document}
          onClose={closeModal}
          onDeleted={handleDeleted}
          onSessionError={handleSessionError}
        />
      )}
      {activeModal?.kind === "versions" && (
        <VersionsModal document={activeModal.document} onClose={closeModal} onSessionError={handleSessionError} />
      )}
    </div>
  );
}
