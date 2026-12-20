import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useHandleSessionError } from "../auth/useHandleSessionError";
import { listSessions, type SessionSummary } from "./api";
import { messageForSessionListError } from "./messages";

export type SessionListStatus = "loading" | "ready" | "error";

// Yêu cầu đổi phiên đang xem. Mỗi lần bấm tạo object mới để màn hội thoại
// biết cần tải lại, còn noteSession chỉ cập nhật phiên đang làm việc.
export interface SelectionRequest {
  sessionId: string | null;
}

export interface ChatSessionsValue {
  items: SessionSummary[];
  status: SessionListStatus;
  error: string | null;
  query: string;
  setQuery: (query: string) => void;
  refresh: () => void;
  activeSessionId: string | null;
  selection: SelectionRequest;
  openSession: (sessionId: string) => void;
  startNewSession: () => void;
  noteSession: (sessionId: string | null) => void;
}

const ChatSessionsContext = createContext<ChatSessionsValue | null>(null);

export function useChatSessions(): ChatSessionsValue {
  const value = useContext(ChatSessionsContext);
  if (value === null) {
    throw new Error("useChatSessions cần ChatSessionsProvider (đã có sẵn trong ChatLayout).");
  }
  return value;
}

export function ChatSessionsProvider({ children }: { children: ReactNode }) {
  const handleSessionError = useHandleSessionError();
  const [items, setItems] = useState<SessionSummary[]>([]);
  const [status, setStatus] = useState<SessionListStatus>("loading");
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [reloadToken, setReloadToken] = useState(0);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [selection, setSelection] = useState<SelectionRequest>({ sessionId: null });
  const latest = useRef(0);

  useEffect(() => {
    const ticket = ++latest.current;
    listSessions(query)
      .then((list) => {
        if (ticket !== latest.current) {
          return;
        }
        setItems(list.items);
        setStatus("ready");
        setError(null);
      })
      .catch((caught: unknown) => {
        if (ticket !== latest.current || handleSessionError(caught)) {
          return;
        }
        setStatus("error");
        setError(messageForSessionListError(caught));
      });
  }, [query, reloadToken, handleSessionError]);

  const refresh = useCallback(() => setReloadToken((token) => token + 1), []);
  const openSession = useCallback((sessionId: string) => {
    setActiveSessionId(sessionId);
    setSelection({ sessionId });
  }, []);
  const startNewSession = useCallback(() => {
    setActiveSessionId(null);
    setSelection({ sessionId: null });
  }, []);

  const value = useMemo<ChatSessionsValue>(
    () => ({
      items,
      status,
      error,
      query,
      setQuery,
      refresh,
      activeSessionId,
      selection,
      openSession,
      startNewSession,
      noteSession: setActiveSessionId,
    }),
    [items, status, error, query, refresh, activeSessionId, selection, openSession, startNewSession],
  );
  return <ChatSessionsContext.Provider value={value}>{children}</ChatSessionsContext.Provider>;
}
