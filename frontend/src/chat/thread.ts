import type { Citation } from "./api";

// Mô hình hiển thị của luồng hội thoại. Mọi trạng thái (từ chối, hỏi làm rõ,
// lỗi) đều là bong bóng trợ lý, không dùng alert.
export type ThreadItem =
  | { kind: "user"; id: string; text: string; at: string }
  | { kind: "answer"; id: string; answerId: string; text: string; citations: Citation[]; at: string }
  | { kind: "notice"; id: string; tone: "refused" | "clarification" | "error"; text: string; at: string; retry?: () => void };

let counter = 0;

export function nextItemId(): string {
  counter += 1;
  return "local-" + counter;
}
