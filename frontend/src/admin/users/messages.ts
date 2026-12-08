import { ApiError } from "../../app/api/errors";

// Thông báo tiếng Việt cho lỗi quản trị tài khoản. Mã lỗi theo hợp đồng
// auth.users_* và admin.stats 1.0.0.
export function messageForAdminError(error: unknown): string {
  if (!(error instanceof ApiError)) {
    return "Thao tác không thành công. Vui lòng thử lại.";
  }
  if (error.kind === "network") {
    return "Không kết nối được tới máy chủ. Kiểm tra kết nối rồi thử lại.";
  }
  switch (error.code) {
    case "email_exists":
      return "Email đã được dùng cho tài khoản khác. Chọn email khác.";
    case "invalid_input":
      return "Dữ liệu nhập chưa hợp lệ. Kiểm tra email, họ tên, vai trò và khóa tuyển sinh.";
    case "not_found":
      return "Không tìm thấy tài khoản. Danh sách có thể đã thay đổi, tải lại trang.";
    case "forbidden":
      return "Tài khoản của bạn không có quyền quản trị.";
    case "file_too_large":
      return "Tệp nhập vượt giới hạn kích thước.";
    case "unsupported_media_type":
      return "Chỉ chấp nhận tệp CSV cho thao tác nhập theo lô.";
    case "rate_limited":
      return error.retryAfterSeconds !== null
        ? "Quá nhiều yêu cầu. Vui lòng thử lại sau " + error.retryAfterSeconds + " giây."
        : "Quá nhiều yêu cầu. Vui lòng thử lại sau.";
    default:
      return error.message;
  }
}
