const DEFAULT_API_ORIGIN = "http://localhost:8000";

// Hàm cấu hình duy nhất cho origin backend, dùng chung cho request API và URL tệp.
export function getApiOrigin(): string {
  const configured = import.meta.env.VITE_API_ORIGIN;
  const origin = configured && configured.trim() !== "" ? configured : DEFAULT_API_ORIGIN;
  return origin.replace(/\/+$/, "");
}
