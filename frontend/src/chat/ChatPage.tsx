import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "../app/api/errors";
import { useHandleSessionError } from "../auth/useHandleSessionError";
import { useSession } from "../auth/useSession";
import { continueChat, getSession, openCitationFile, postChat, type ChatReply, type Citation, type HistoryMessage } from "./api";
import { useChatSessions } from "./ChatContext";
import { Composer } from "./Composer";
import { MessageBubble } from "./MessageBubble";
import { isRetryable, messageForChatError, messageForFileError } from "./messages";
import { nextItemId, type ThreadItem } from "./thread";

const FILE_NOT_FOUND_TEXT = "Không mở được tài liệu này: tài liệu có thể đã bị xóa hoặc quyền truy cập của bạn đã thay đổi.";

function historyToThread(messages: HistoryMessage[]): ThreadItem[] {
  return messages.map((message): ThreadItem => {
    if (message.role === "user") {
      return { kind: "user", id: message.message_id, text: message.question, at: message.created_at };
    }
    if (message.status === "answered" && message.answer_id !== undefined && message.answer !== undefined) {
      return {
        kind: "answer",
        id: message.message_id,
        answerId: message.answer_id,
        text: message.answer,
        citations: message.citations ?? [],
        at: message.created_at,
      };
    }
    return {
      kind: "notice",
      id: message.message_id,
      tone: message.status === "clarification_required" ? "clarification" : "refused",
      text: message.message ?? "Trợ lý không có câu trả lời cho câu hỏi này.",
      at: message.created_at,
    };
  });
}

interface PendingClarification {
  clarificationId: string;
}

export function ChatPage() {
  const session = useSession();
  const handleSessionError = useHandleSessionError();
  const { selection, noteSession, refresh } = useChatSessions();

  const [items, setItems] = useState<ThreadItem[]>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [clarification, setClarification] = useState<PendingClarification | null>(null);
  const [sending, setSending] = useState(false);
  const [loadingSession, setLoadingSession] = useState(false);
  const [lockSeconds, setLockSeconds] = useState(0);
  const [fileNotice, setFileNotice] = useState<{ itemId: string; text: string } | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);
  const loadTicket = useRef(0);

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: "end" });
  }, [items, sending]);

  useEffect(() => {
    if (lockSeconds <= 0) {
      return;
    }
    const timer = setTimeout(() => setLockSeconds((value) => value - 1), 1000);
    return () => clearTimeout(timer);
  }, [lockSeconds]);

  // Đổi phiên theo thanh bên: "phiên mới" xóa luồng, chọn phiên thì tải lịch sử.
  useEffect(() => {
    const ticket = ++loadTicket.current;
    setClarification(null);
    setFileNotice(null);
    setLockSeconds(0);
    if (selection.sessionId === null) {
      setItems([]);
      setSessionId(null);
      setLoadingSession(false);
      return;
    }
    const target = selection.sessionId;
    setLoadingSession(true);
    getSession(target)
      .then((detail) => {
        if (ticket !== loadTicket.current) {
          return;
        }
        setItems(historyToThread(detail.messages));
        setSessionId(detail.session_id);
        setLoadingSession(false);
      })
      .catch((caught: unknown) => {
        if (ticket !== loadTicket.current || handleSessionError(caught)) {
          return;
        }
        setItems([
          {
            kind: "notice",
            id: nextItemId(),
            tone: "error",
            text:
              caught instanceof ApiError && caught.code === "session_not_found"
                ? "Phiên hỏi đáp này không còn tồn tại."
                : "Không tải được phiên hỏi đáp. Hãy chọn lại phiên hoặc thử lại sau.",
            at: new Date().toISOString(),
          },
        ]);
        setSessionId(null);
        setLoadingSession(false);
        refresh();
      });
  }, [selection, handleSessionError, refresh]);

  const execute = useCallback(
    async (call: () => Promise<ChatReply>, replaceId: string | null) => {
      setSending(true);
      if (replaceId !== null) {
        setItems((current) => current.filter((item) => item.id !== replaceId));
      }
      try {
        const reply = await call();
        const at = new Date().toISOString();
        setSessionId(reply.session_id);
        noteSession(reply.session_id);
        if (reply.status === "answered") {
          setClarification(null);
          setItems((current) => [
            ...current,
            { kind: "answer", id: nextItemId(), answerId: reply.answer_id, text: reply.answer, citations: reply.citations, at },
          ]);
        } else if (reply.status === "clarification_required") {
          setClarification({ clarificationId: reply.clarification_id });
          setItems((current) => [...current, { kind: "notice", id: nextItemId(), tone: "clarification", text: reply.message, at }]);
        } else {
          setClarification(null);
          setItems((current) => [...current, { kind: "notice", id: nextItemId(), tone: "refused", text: reply.message, at }]);
        }
        refresh();
      } catch (caught) {
        if (handleSessionError(caught)) {
          return;
        }
        if (caught instanceof ApiError) {
          if (caught.code === "session_not_found") {
            setSessionId(null);
            noteSession(null);
          }
          if (caught.code === "clarification_not_found" || caught.code === "clarification_conflict") {
            setClarification(null);
          }
          if (caught.code === "rate_limited" && caught.retryAfterSeconds !== null) {
            setLockSeconds(caught.retryAfterSeconds);
          }
        }
        const id = nextItemId();
        const notice: ThreadItem = {
          kind: "notice",
          id,
          tone: "error",
          text: messageForChatError(caught),
          at: new Date().toISOString(),
          retry: isRetryable(caught) ? () => void execute(call, id) : undefined,
        };
        setItems((current) => [...current, notice]);
      } finally {
        setSending(false);
      }
    },
    [handleSessionError, noteSession, refresh],
  );

  const send = (text: string) => {
    const activeSession = sessionId;
    const pending = clarification;
    setFileNotice(null);
    setItems((current) => [...current, { kind: "user", id: nextItemId(), text, at: new Date().toISOString() }]);
    if (pending !== null && activeSession !== null) {
      void execute(() => continueChat(pending.clarificationId, text, activeSession), null);
    } else {
      void execute(() => postChat(text, activeSession), null);
    }
  };

  const openCitation = async (itemId: string, citation: Citation) => {
    if (citation.file_url === undefined) {
      return;
    }
    setFileNotice(null);
    try {
      const outcome = await openCitationFile(citation.file_url);
      if (outcome === "not_found") {
        setFileNotice({ itemId, text: FILE_NOT_FOUND_TEXT });
      }
    } catch (caught) {
      if (!handleSessionError(caught)) {
        setFileNotice({ itemId, text: messageForFileError(caught) });
      }
    }
  };

  const empty = items.length === 0 && !sending && !loadingSession;

  return (
    <div className="flex flex-col gap-gutter-lg min-h-full">
      <section aria-label="Hội thoại" className="max-w-4xl w-full mx-auto flex flex-col gap-gutter-lg flex-1">
        {empty && (
          <p className="font-body text-body-md text-light-on-surface-variant text-center py-gutter-xl">
            Đặt câu hỏi về tài liệu mà tài khoản của bạn được phép xem. Trợ lý sẽ trả lời kèm nguồn trích dẫn.
          </p>
        )}
        {loadingSession && (
          <p role="status" className="font-body text-body-md text-light-on-surface-variant text-center">
            Đang tải phiên hỏi đáp…
          </p>
        )}
        {items.map((item) => (
          <MessageBubble
            key={item.id}
            item={item}
            userName={session?.user.full_name ?? ""}
            fileNotice={fileNotice}
            retryDisabled={sending || lockSeconds > 0}
            onOpenCitation={(itemId, citation) => void openCitation(itemId, citation)}
          />
        ))}
        {sending && (
          <p role="status" className="font-body text-body-md text-light-on-surface-variant">
            Đang tra cứu tài liệu và soạn câu trả lời…
          </p>
        )}
        <div ref={endRef} />
      </section>
      <Composer sending={sending} lockSeconds={lockSeconds} awaitingClarification={clarification !== null} onSend={send} />
    </div>
  );
}
