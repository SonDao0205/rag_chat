// Kiểu lỗi chuẩn hóa của tầng giao tiếp, theo mục Lỗi HTTP trong docs/API.md.
export type ApiErrorKind = "http" | "network" | "invalid_body";

const FALLBACK_CODE_BY_STATUS: Record<number, string> = {
  401: "unauthorized",
  403: "forbidden",
  404: "not_found",
  409: "conflict",
  413: "payload_too_large",
  415: "unsupported_media_type",
  422: "validation_error",
  429: "rate_limited",
  503: "service_unavailable",
  504: "deadline_exceeded",
};

export function fallbackCodeForStatus(status: number): string {
  return FALLBACK_CODE_BY_STATUS[status] ?? "http_error";
}

export interface ApiErrorInit {
  kind: ApiErrorKind;
  status: number | null;
  code: string;
  message: string;
  request_id: string | null;
  retryAfterSeconds: number | null;
}

export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status: number | null;
  readonly code: string;
  readonly request_id: string | null;
  readonly retryAfterSeconds: number | null;

  constructor(init: ApiErrorInit) {
    super(init.message);
    this.name = "ApiError";
    this.kind = init.kind;
    this.status = init.status;
    this.code = init.code;
    this.request_id = init.request_id;
    this.retryAfterSeconds = init.retryAfterSeconds;
  }
}

export function networkError(): ApiError {
  return new ApiError({
    kind: "network",
    status: null,
    code: "network_error",
    message: "Không kết nối được tới backend.",
    request_id: null,
    retryAfterSeconds: null,
  });
}

export function parseRetryAfterSeconds(headerValue: string | null): number | null {
  if (headerValue === null) {
    return null;
  }
  const seconds = Number(headerValue);
  if (Number.isFinite(seconds) && seconds >= 0) {
    return Math.floor(seconds);
  }
  const dateMs = Date.parse(headerValue);
  if (Number.isFinite(dateMs)) {
    return Math.max(0, Math.ceil((dateMs - Date.now()) / 1000));
  }
  return null;
}
