import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiError } from "../../app/api/errors";
import { useSession } from "../../auth/useSession";
import { useHandleSessionError } from "../../auth/useHandleSessionError";
import { fetchStats, listUsers, type AdminUser, type StatsResponse } from "./api";
import { ConfirmStatusModal } from "./ConfirmStatusModal";
import { CreateUserModal } from "./CreateUserModal";
import { EditUserModal } from "./EditUserModal";
import { ImportUsersModal } from "./ImportUsersModal";
import { messageForAdminError } from "./messages";
import { PasswordResetModal } from "./PasswordResetModal";
import { StatsCards } from "./StatsCards";
import { SearchField } from "./UsersToolbar";
import { UsersTable } from "./UsersTable";

type ActiveModal =
  | { kind: "create" }
  | { kind: "edit"; user: AdminUser }
  | { kind: "status"; user: AdminUser }
  | { kind: "reset"; user: AdminUser }
  | { kind: "import" }
  | null;

// Màn quản trị tài khoản theo design/admin_management_user_set_role.html.
// Hợp đồng auth.users_list chưa có tham số q nên ô tìm lọc phía client trên
// danh sách đã tải.
export function UsersPage() {
  const session = useSession();
  const handleSessionError = useHandleSessionError();
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [activeModal, setActiveModal] = useState<ActiveModal>(null);

  const [stats, setStats] = useState<StatsResponse | null>(null);
  const [statsLoading, setStatsLoading] = useState(true);
  const [statsError, setStatsError] = useState<string | null>(null);

  const loadUsers = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const page = await listUsers();
      setUsers(page.items);
      setTotal(page.total);
    } catch (caught) {
      if (!handleSessionError(caught)) {
        setLoadError(messageForAdminError(caught));
      }
    } finally {
      setLoading(false);
    }
  }, [handleSessionError]);

  const loadStats = useCallback(async () => {
    setStatsLoading(true);
    setStatsError(null);
    try {
      setStats(await fetchStats());
    } catch (caught) {
      if (!handleSessionError(caught)) {
        setStatsError(errorTextForStats(caught));
      }
    } finally {
      setStatsLoading(false);
    }
  }, [handleSessionError]);

  useEffect(() => {
    void loadUsers();
    void loadStats();
  }, [loadUsers, loadStats]);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (needle === "") {
      return users;
    }
    return users.filter(
      (user) => user.full_name.toLowerCase().includes(needle) || user.email.toLowerCase().includes(needle),
    );
  }, [users, query]);

  function replaceUser(next: AdminUser) {
    setUsers((current) => current.map((user) => (user.user_id === next.user_id ? next : user)));
  }

  function closeModal() {
    setActiveModal(null);
  }

  function handleUpdated(user: AdminUser, message: string) {
    replaceUser(user);
    setNotice(message);
    closeModal();
  }

  function handleCreated(user: AdminUser) {
    setUsers((current) => [user, ...current]);
    setTotal((current) => current + 1);
    setNotice("Đã cấp tài khoản cho " + user.email + ". Người dùng phải đổi mật khẩu ở lần đăng nhập đầu.");
    closeModal();
  }

  function handleReset(userId: string) {
    const target = users.find((user) => user.user_id === userId);
    if (target !== undefined) {
      replaceUser({ ...target, is_change_pass: false });
    }
    setNotice("Đã đặt lại mật khẩu tạm. Người dùng phải đổi mật khẩu ở lần đăng nhập kế tiếp.");
  }

  return (
    <div className="flex flex-col gap-gutter-xl">
      <header className="flex flex-wrap items-center justify-between gap-gutter-md">
        <div>
          <h1 className="font-headline text-headline-lg text-light-on-surface">Tài khoản &amp; Phân quyền</h1>
          <p className="font-body text-body-md text-light-on-surface-variant mt-gutter-xs">
            Cấp tài khoản nội bộ bằng email. Quyền truy cập tài liệu AI suy ra từ vai trò người dùng.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-gutter-sm">
          <button
            type="button"
            onClick={() => setActiveModal({ kind: "import" })}
            className="inline-flex items-center justify-center gap-gutter-sm px-gutter-lg py-gutter-sm rounded-full bg-light-surface-container-lowest text-light-primary border border-light-outline-variant font-label text-label-lg hover:bg-light-surface-container-low transition-colors duration-state-change"
          >
            <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
              upload_file
            </span>
            <span>Nhập theo lô</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveModal({ kind: "create" })}
            className="inline-flex items-center justify-center gap-gutter-sm px-gutter-lg py-gutter-sm rounded-full bg-light-primary text-light-on-primary font-label text-label-lg hover:bg-light-primary-container transition-colors duration-state-change"
          >
            <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
              person_add
            </span>
            <span>Cấp tài khoản</span>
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
            onClick={() => void loadUsers()}
            className="px-gutter-md py-gutter-xs rounded-full bg-light-surface-container-lowest text-light-on-surface font-label text-label-md"
          >
            Tải lại
          </button>
        </div>
      )}

      <StatsCards stats={stats} loading={statsLoading} error={statsError} />

      <section aria-label="Danh sách tài khoản" className="flex flex-col gap-gutter-md">
        <div className="flex flex-wrap items-center justify-between gap-gutter-md">
          <div className="flex items-baseline gap-gutter-sm">
            <h2 className="font-headline text-headline-md text-light-on-surface">Danh sách tài khoản đã cấp</h2>
            {!loading && (
              <span className="font-mono text-mono-md text-light-on-surface-variant tabular-nums">
                {total} tài khoản
              </span>
            )}
          </div>
          <SearchField value={query} onChange={setQuery} />
        </div>

        {loading ? (
          <p className="font-body text-body-md text-light-on-surface-variant">Đang tải danh sách tài khoản…</p>
        ) : (
          <UsersTable
            items={filtered}
            currentUserId={session?.user.user_id ?? null}
            onEdit={(user) => setActiveModal({ kind: "edit", user })}
            onToggleStatus={(user) => setActiveModal({ kind: "status", user })}
            onResetPassword={(user) => setActiveModal({ kind: "reset", user })}
          />
        )}
      </section>

      {activeModal?.kind === "create" && (
        <CreateUserModal onClose={closeModal} onCreated={handleCreated} onSessionError={handleSessionError} />
      )}

      {activeModal?.kind === "edit" && (
        <EditUserModal
          user={activeModal.user}
          onClose={closeModal}
          onUpdated={handleUpdated}
          onSessionError={handleSessionError}
        />
      )}

      {activeModal?.kind === "status" && (
        <ConfirmStatusModal
          user={activeModal.user}
          onClose={closeModal}
          onUpdated={handleUpdated}
          onSessionError={handleSessionError}
        />
      )}

      {activeModal?.kind === "reset" && (
        <PasswordResetModal
          user={activeModal.user}
          onClose={closeModal}
          onReset={handleReset}
          onSessionError={handleSessionError}
        />
      )}

      {activeModal?.kind === "import" && (
        <ImportUsersModal onClose={closeModal} onImported={setNotice} onSessionError={handleSessionError} />
      )}
    </div>
  );
}

function errorTextForStats(error: unknown): string {
  if (error instanceof ApiError && error.kind === "network") {
    return "Không tải được số liệu thống kê.";
  }
  return messageForAdminError(error);
}
