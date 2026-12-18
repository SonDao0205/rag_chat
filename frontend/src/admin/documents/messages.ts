import { ApiError } from "../../app/api/errors";

// Thông báo tiếng Việt cho lỗi kho tài liệu. Mã lỗi theo hợp đồng documents.*
// và document_groups.* 1.0.0.
export function messageForDocumentError(error: unknown): string {
  if (!(error instanceof ApiError)) {
    return "Thao tác không thành công. Vui lòng thử lại.";
  }
  if (error.kind === "network") {
    return "Không kết nối được tới máy chủ. Kiểm tra kết nối rồi thử lại.";
  }
  switch (error.code) {
    case "version_conflict":
      return "Phiên bản này đã tồn tại với nội dung tệp khác. Đổi số phiên bản hoặc dùng đúng tệp đã nạp.";
    case "file_too_large":
      return "Tệp vượt giới hạn 30 MB. Chọn tệp nhỏ hơn.";
    case "unsupported_media_type":
      return "Chỉ chấp nhận PDF có lớp văn bản, DOCX hoặc TXT.";
    case "invalid_input":
      return "Tệp hỏng, không trích xuất được văn bản hoặc thông tin nhập chưa hợp lệ. Kiểm tra lại rồi thử lại.";
    case "document_busy":
      return "Tài liệu đang có tác vụ nạp chờ hoặc đang chạy nên chưa thể xóa. Thử lại khi tác vụ kết thúc.";
    case "effective_date_conflict":
      return "Trong cùng phạm vi khóa đã có phiên bản khác bắt đầu cùng ngày. Chọn ngày hiệu lực khác.";
    case "group_not_empty":
      return "Nhóm còn tài liệu nên chưa thể xóa. Chuyển hoặc xóa tài liệu trong nhóm trước.";
    case "group_exists":
      return "Tên nhóm đã tồn tại. Chọn tên khác.";
    case "not_found":
      return "Không tìm thấy mục này. Danh sách có thể đã thay đổi, tải lại trang.";
    case "forbidden":
      return "Tài khoản của bạn không có quyền quản trị.";
    case "rate_limited":
      return error.retryAfterSeconds !== null
        ? "Quá nhiều yêu cầu. Vui lòng thử lại sau " + error.retryAfterSeconds + " giây."
        : "Quá nhiều yêu cầu. Vui lòng thử lại sau.";
    default:
      return error.message;
  }
}
