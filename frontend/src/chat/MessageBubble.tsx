import type { ReactNode } from "react";
import { initialsOf } from "../auth/session";
import type { Citation } from "./api";
import { CitationList } from "./CitationList";
import { FeedbackButtons } from "./FeedbackButtons";
import { Markdown } from "./markdown";
import type { ThreadItem } from "./thread";
import { formatClock } from "./time";

function AssistantShell({ at, tone, children }: { at: string; tone?: "error"; children: ReactNode }) {
  return (
    <div className="flex items-start gap-gutter-sm">
      <div className="w-9 h-9 rounded-full bg-light-tertiary-container text-light-on-tertiary-container flex items-center justify-center shrink-0">
        <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
          smart_toy
        </span>
      </div>
      <div className="flex-1 min-w-0 flex flex-col gap-gutter-xs">
        <div className="flex items-center gap-gutter-sm">
          <span className="font-label text-label-md text-light-on-surface">RAG</span>
          <span className="font-mono text-mono-md text-light-on-surface-variant">{formatClock(at)}</span>
        </div>
        <div
          className={
            "border rounded-lg p-gutter-md flex flex-col gap-gutter-sm " +
            (tone === "error"
              ? "bg-light-error-container border-light-error text-light-on-error-container"
              : "bg-light-surface-container-lowest border-light-outline-variant")
          }
        >
          {children}
        </div>
      </div>
    </div>
  );
}

export interface MessageBubbleProps {
  item: ThreadItem;
  userName: string;
  fileNotice: { itemId: string; text: string } | null;
  // Khóa nút Thử lại khi đang gửi hoặc đang chờ hết Retry-After.
  retryDisabled: boolean;
  onOpenCitation: (itemId: string, citation: Citation) => void;
}

export function MessageBubble({ item, userName, fileNotice, retryDisabled, onOpenCitation }: MessageBubbleProps) {
  if (item.kind === "user") {
    return (
      <div className="flex items-start justify-end gap-gutter-sm">
        <div className="max-w-[80%] flex flex-col items-end gap-gutter-xs">
          <span className="font-mono text-mono-md text-light-on-surface-variant">{formatClock(item.at)}</span>
          <div className="bg-light-primary text-light-on-primary rounded-lg px-gutter-md py-gutter-sm font-body text-body-md whitespace-pre-wrap break-words">
            {item.text}
          </div>
        </div>
        <div className="w-9 h-9 rounded-full bg-light-primary-container text-light-on-primary-container flex items-center justify-center font-label text-label-md shrink-0">
          {initialsOf(userName)}
        </div>
      </div>
    );
  }
  if (item.kind === "answer") {
    const open = (index: number) => {
      const citation = item.citations[index - 1];
      if (citation !== undefined) {
        onOpenCitation(item.id, citation);
      }
    };
    return (
      <AssistantShell at={item.at}>
        <Markdown text={item.text} citations={item.citations} onCitationClick={open} />
        <CitationList citations={item.citations} onOpen={(citation) => onOpenCitation(item.id, citation)} />
        {fileNotice !== null && fileNotice.itemId === item.id && (
          <p role="status" className="font-body text-body-sm text-light-error">
            {fileNotice.text}
          </p>
        )}
        <FeedbackButtons answerId={item.answerId} />
      </AssistantShell>
    );
  }
  return (
    <AssistantShell at={item.at} tone={item.tone === "error" ? "error" : undefined}>
      <p
        role={item.tone === "error" ? "alert" : undefined}
        className="font-body text-body-md whitespace-pre-wrap break-words"
      >
        {item.text}
      </p>
      {item.retry !== undefined && (
        <button
          type="button"
          onClick={item.retry}
          disabled={retryDisabled}
          className="self-start px-gutter-md py-gutter-xs rounded-full border border-current font-label text-label-md hover:bg-light-surface-container transition-colors duration-state-change disabled:opacity-50"
        >
          Thử lại
        </button>
      )}
    </AssistantShell>
  );
}
