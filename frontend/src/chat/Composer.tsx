import { useState, type FormEvent, type KeyboardEvent } from "react";

export interface ComposerProps {
  sending: boolean;
  // Giây còn khóa gửi sau lỗi 429; 0 là không khóa.
  lockSeconds: number;
  awaitingClarification: boolean;
  onSend: (text: string) => void;
}

export function Composer({ sending, lockSeconds, awaitingClarification, onSend }: ComposerProps) {
  const [text, setText] = useState("");
  const locked = sending || lockSeconds > 0;
  const empty = text.trim() === "";

  const submit = () => {
    if (locked || empty) {
      return;
    }
    onSend(text.trim());
    setText("");
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    submit();
  };

  // Enter gửi, Shift+Enter xuống dòng. Bỏ qua khi đang gõ tiếng Việt bằng IME.
  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submit();
    }
  };

  return (
    <footer className="sticky bottom-0 border-t border-light-outline-variant bg-light-surface-container-lowest -mx-gutter-xl -mb-gutter-lg px-gutter-xl py-gutter-md">
      <div className="max-w-4xl w-full mx-auto flex flex-col gap-gutter-xs">
        <form
          onSubmit={handleSubmit}
          className="flex items-end gap-gutter-sm bg-light-surface-container-low border border-light-outline-variant rounded-xl p-gutter-sm"
        >
          <label className="flex-1">
            <span className="sr-only">Câu hỏi của bạn</span>
            <textarea
              rows={2}
              value={text}
              onChange={(event) => setText(event.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={awaitingClarification ? "Nhập thông tin bổ sung để trợ lý làm rõ…" : "Nhập câu hỏi về tài liệu..."}
              className="w-full resize-none bg-transparent font-body text-body-md text-light-on-surface placeholder:text-light-on-surface-variant outline-none"
            />
          </label>
          <button
            type="submit"
            aria-label="Gửi câu hỏi"
            disabled={locked || empty}
            className="w-10 h-10 shrink-0 rounded-full bg-light-primary text-light-on-primary inline-flex items-center justify-center disabled:opacity-50 transition-opacity duration-state-change"
          >
            <span className="material-symbols-outlined" aria-hidden="true">
              arrow_upward
            </span>
          </button>
        </form>
        {lockSeconds > 0 && (
          <p role="status" className="font-body text-body-sm text-light-on-surface-variant">
            {"Có thể gửi lại sau " + lockSeconds + " giây."}
          </p>
        )}
        <p className="font-body text-body-sm text-light-on-surface-variant text-center">
          Câu trả lời do hệ thống tạo ra từ tài liệu đã duyệt. Hãy đối chiếu với nguồn trích dẫn và văn bản gốc trước khi dùng.
        </p>
      </div>
    </footer>
  );
}
