import { useEffect, useMemo, useState } from "react";
import { useChatSessions } from "./ChatContext";
import { formatClock, groupSessions } from "./time";

const SEARCH_DEBOUNCE_MS = 300;

// Phần lịch sử phiên của thanh bên hỏi đáp: phiên mới, tìm kiếm có debounce
// và danh sách nhóm theo ngày Việt Nam.
export function ChatSidebar() {
  const { items, status, error, query, setQuery, refresh, activeSessionId, openSession, startNewSession } = useChatSessions();
  const [draft, setDraft] = useState(query);

  useEffect(() => {
    if (draft.trim() === query.trim()) {
      return;
    }
    const timer = setTimeout(() => setQuery(draft), SEARCH_DEBOUNCE_MS);
    return () => clearTimeout(timer);
  }, [draft, query, setQuery]);

  const groups = useMemo(() => groupSessions(items, Date.now()), [items]);
  const searching = query.trim() !== "";

  return (
    <>
      <button
        type="button"
        onClick={startNewSession}
        className="w-full inline-flex items-center justify-center gap-gutter-sm px-gutter-md py-gutter-sm rounded-full bg-light-primary text-light-on-primary font-label text-label-lg hover:opacity-90 transition-opacity duration-state-change"
      >
        <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
          add
        </span>
        <span>Phiên hỏi đáp mới</span>
      </button>

      <label className="relative flex items-center">
        <span
          className="material-symbols-outlined text-light-on-surface-variant text-[18px] absolute left-gutter-md pointer-events-none"
          aria-hidden="true"
        >
          search
        </span>
        <input
          type="search"
          aria-label="Tìm lịch sử phiên"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          placeholder="Tìm phiên hỏi đáp..."
          className="w-full rounded-full bg-light-surface-container-lowest border border-light-outline-variant pl-10 pr-gutter-md py-gutter-xs font-body text-body-md text-light-on-surface placeholder:text-light-on-surface-variant"
        />
      </label>

      <nav aria-label="Lịch sử các phiên" className="flex flex-col gap-gutter-md">
        {status === "loading" && items.length === 0 && (
          <p role="status" className="px-gutter-sm font-body text-body-sm text-light-on-surface-variant">
            Đang tải lịch sử phiên…
          </p>
        )}
        {status === "error" && (
          <div role="alert" className="px-gutter-sm flex flex-col gap-gutter-xs">
            <p className="font-body text-body-sm text-light-error">{error}</p>
            <button
              type="button"
              onClick={refresh}
              className="self-start font-label text-label-md text-light-primary hover:underline"
            >
              Thử lại
            </button>
          </div>
        )}
        {status === "ready" && groups.length === 0 && (
          <p className="px-gutter-sm font-body text-body-sm text-light-on-surface-variant">
            {searching ? "Không có phiên nào khớp từ khóa." : "Chưa có phiên hỏi đáp nào."}
          </p>
        )}
        {groups.map((group) => (
          <section key={group.id} aria-label={group.label} className="flex flex-col gap-gutter-xs">
            <h2 className="px-gutter-sm font-label text-label-sm text-light-on-surface-variant uppercase tracking-wider">
              {group.label}
            </h2>
            <ul className="flex flex-col gap-gutter-xs">
              {group.items.map((item) => {
                const active = item.session_id === activeSessionId;
                return (
                  <li key={item.session_id}>
                    <button
                      type="button"
                      aria-current={active ? "true" : undefined}
                      onClick={() => openSession(item.session_id)}
                      className={
                        "w-full text-left flex flex-col gap-0.5 px-gutter-sm py-gutter-xs rounded-lg transition-colors duration-state-change " +
                        (active
                          ? "bg-light-secondary-container text-light-on-secondary-container"
                          : "text-light-on-surface hover:bg-light-surface-container")
                      }
                    >
                      <span className="font-label text-label-md truncate">{item.title}</span>
                      <span className="font-mono text-mono-md text-light-on-surface-variant">
                        {formatClock(item.updated_at) + " · " + item.message_count + " tin nhắn"}
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          </section>
        ))}
      </nav>
    </>
  );
}
