import { request, resolveFileUrl } from "../app/api/client";
import { ApiError, fallbackCodeForStatus } from "../app/api/errors";

// Hình dạng theo hợp đồng chat.* 1.0.0 đã duyệt.
export interface Citation {
  citation_id: string;
  doc_id: string;
  version: string;
  chunk_id: string;
  title: string;
  effective_date: string;
  expires_on: string | null;
  excerpt: string;
  location: { page?: number; section?: string };
  // Chỉ có khi người hỏi còn quyền mở tài liệu; đường dẫn tương đối dưới /uploads/.
  file_url?: string;
}

export type ChatReply =
  | { status: "answered"; session_id: string; answer_id: string; answer: string; citations: Citation[]; request_id: string }
  | {
      status: "clarification_required";
      session_id: string;
      clarification_id: string;
      message: string;
      expires_at: string;
      request_id: string;
    }
  | { status: "refused"; session_id: string; message: string; request_id: string };

export interface SessionSummary {
  session_id: string;
  title: string;
  message_count: number;
  created_at: string;
  updated_at: string;
}

export interface SessionList {
  items: SessionSummary[];
  total: number;
}

export interface UserHistoryMessage {
  message_id: string;
  role: "user";
  question: string;
  created_at: string;
}

export interface AssistantHistoryMessage {
  message_id: string;
  role: "assistant";
  status: string;
  answer_id?: string;
  answer?: string;
  citations?: Citation[];
  message?: string;
  created_at: string;
}

export type HistoryMessage = UserHistoryMessage | AssistantHistoryMessage;

export interface SessionDetail {
  session_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  messages: HistoryMessage[];
}

// Docs chưa chốt tập giá trị; interfaces.md mục 30 đề xuất hai giá trị này.
export type FeedbackRating = "helpful" | "not_helpful";

export function postChat(question: string, sessionId: string | null): Promise<ChatReply> {
  return request<ChatReply>("/chat", { method: "POST", body: { question, session_id: sessionId } });
}

export function continueChat(clarificationId: string, supplement: string, sessionId: string): Promise<ChatReply> {
  return request<ChatReply>("/chat", {
    method: "POST",
    body: { clarification_id: clarificationId, supplement, session_id: sessionId },
  });
}

export function listSessions(query: string): Promise<SessionList> {
  const q = query.trim();
  const path = q === "" ? "/chat/sessions" : "/chat/sessions?q=" + encodeURIComponent(q);
  return request<SessionList>(path);
}

export function getSession(sessionId: string): Promise<SessionDetail> {
  return request<SessionDetail>("/chat/sessions/" + encodeURIComponent(sessionId));
}

export async function putFeedback(answerId: string, rating: FeedbackRating): Promise<void> {
  await request<void>("/chat/answers/" + encodeURIComponent(answerId) + "/feedback", {
    method: "PUT",
    body: { rating },
  });
}

async function fileError(response: Response): Promise<ApiError> {
  let code = fallbackCodeForStatus(response.status);
  let message = "Không mở được tệp (HTTP " + response.status + ").";
  try {
    const body = (await response.json()) as { code?: unknown; message?: unknown };
    if (typeof body.code === "string") {
      code = body.code;
    }
    if (typeof body.message === "string") {
      message = body.message;
    }
  } catch {
    // Phản hồi không phải JSON, giữ mã suy từ status.
  }
  return new ApiError({ kind: "http", status: response.status, code, message, request_id: null, retryAfterSeconds: null });
}

const BLOB_URL_LIFETIME_MS = 60_000;

// Mở tệp trích dẫn. Tệp /uploads/ xác thực bằng cookie uploads_session, nên
// tải trước để bắt 404 và hiện thông báo thay vì tab trắng. Nếu trình duyệt
// không cho tải chéo nguồn thì mở thẳng đường dẫn ở tab mới.
export async function openCitationFile(fileUrl: string): Promise<"opened" | "not_found"> {
  const url = resolveFileUrl(fileUrl);
  let response: Response;
  try {
    response = await fetch(url, { credentials: "include" });
  } catch {
    window.open(url, "_blank", "noopener");
    return "opened";
  }
  if (response.status === 404) {
    return "not_found";
  }
  if (!response.ok) {
    throw await fileError(response);
  }
  const blobUrl = URL.createObjectURL(await response.blob());
  window.open(blobUrl, "_blank", "noopener");
  setTimeout(() => URL.revokeObjectURL(blobUrl), BLOB_URL_LIFETIME_MS);
  return "opened";
}
