import { ApiError } from "../app/api/errors";

const NETWORK_MESSAGE = "Không kết nối được tới máy chủ. Kiểm tra kết nối rồi thử lại.";

// Thông báo tiếng Việt cho lỗi gửi câu hỏi. Mã lỗi theo hợp đồng chat.post và
// chat.continue 1.0.0.
export function messageForChatError(error: unknown): string {
  if (!(error instanceof ApiError)) {
    return "Không gửi được câu hỏi. Vui lòng thử lại.";
  }
  if (error.kind === "network") {
    return NETWORK_MESSAGE;
  }
  switch (error.code) {
    case "session_not_found":
      return "Phiên hỏi đáp này không còn tồn tại. Hãy đặt câu hỏi để bắt đầu một phiên mới.";
    case "clarification_not_found":
      return "Yêu cầu làm rõ đã hết hạn hoặc không còn. Hãy đặt lại câu hỏi đầy đủ.";
    case "clarification_conflict":
      return "Yêu cầu làm rõ này đã được xử lý trước đó. Hãy đặt lại câu hỏi nếu cần.";
    case "invalid_input":
      return "Câu hỏi chưa hợp lệ. Nhập nội dung rõ ràng rồi gửi lại.";
    case "rate_limited":
      return error.retryAfterSeconds !== null
        ? "Bạn gửi quá nhiều yêu cầu. Vui lòng thử lại sau " + error.retryAfterSeconds + " giây."
        : "Bạn gửi quá nhiều yêu cầu. Vui lòng thử lại sau.";
    case "service_unavailable":
      return "Hệ thống đang bận hoặc tạm thời không khả dụng. Hãy thử lại.";
    case "deadline_exceeded":
      return "Hệ thống phản hồi quá lâu nên đã dừng. Hãy thử lại.";
    default:
      return error.message;
  }
}

// Lỗi tạm thời: giữ nguyên yêu cầu để người dùng bấm thử lại.
export function isRetryable(error: unknown): boolean {
  if (!(error instanceof ApiError)) {
    return false;
  }
  return error.kind === "network" || error.code === "rate_limited" || error.code === "service_unavailable" || error.code === "deadline_exceeded";
}

export function messageForSessionListError(error: unknown): string {
  if (error instanceof ApiError && error.kind === "network") {
    return NETWORK_MESSAGE;
  }
  if (error instanceof ApiError && error.code === "service_unavailable") {
    return "Chưa tải được lịch sử phiên vì hệ thống đang bận.";
  }
  return "Không tải được lịch sử phiên. Hãy thử lại.";
}

export function messageForFeedbackError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.kind === "network") {
      return NETWORK_MESSAGE;
    }
    if (error.status === 404) {
      return "Không tìm thấy câu trả lời để đánh giá.";
    }
    if (error.status === 403) {
      return "Bạn không thể đánh giá câu trả lời này.";
    }
    if (error.code === "service_unavailable") {
      return "Hệ thống đang bận, chưa lưu được đánh giá. Hãy thử lại.";
    }
  }
  return "Chưa lưu được đánh giá. Hãy thử lại.";
}

export function messageForFileError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 403) {
      return "Bạn không còn quyền mở tài liệu này.";
    }
    if (error.kind === "network") {
      return NETWORK_MESSAGE;
    }
  }
  return "Không mở được tài liệu. Hãy thử lại.";
}
