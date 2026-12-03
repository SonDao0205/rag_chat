import { getApiOrigin } from "../config";
import { ApiError, fallbackCodeForStatus, networkError, parseRetryAfterSeconds } from "./errors";
import { getAuthToken } from "./token";

export interface RequestOptions {
  method?: string;
  // Body JSON (object/array) hoặc BodyInit như FormData cho upload multipart.
  body?: unknown;
  headers?: Record<string, string>;
  signal?: AbortSignal;
}

function isBodyInit(value: unknown): value is BodyInit {
  return (
    typeof value === "string" ||
    value instanceof FormData ||
    value instanceof URLSearchParams ||
    value instanceof Blob ||
    value instanceof ArrayBuffer ||
    ArrayBuffer.isView(value)
  );
}

function buildHeaders(options: RequestOptions): Headers {
  const headers = new Headers(options.headers);
  const token = getAuthToken();
  if (token !== null && !headers.has("Authorization")) {
    headers.set("Authorization", "Bearer " + token);
  }
  if (options.body !== undefined && !isBodyInit(options.body) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  return headers;
}

function buildBody(body: unknown): BodyInit | undefined {
  if (body === undefined) {
    return undefined;
  }
  if (isBodyInit(body)) {
    return body;
  }
  return JSON.stringify(body);
}

interface ErrorBody {
  code?: unknown;
  message?: unknown;
  request_id?: unknown;
}

function httpErrorFromResponse(status: number, headers: Headers, body: ErrorBody | null): ApiError {
  const retryAfterSeconds = status === 429 ? parseRetryAfterSeconds(headers.get("Retry-After")) : null;
  if (body === null) {
    return new ApiError({
      kind: "invalid_body",
      status,
      code: fallbackCodeForStatus(status),
      message: "Phản hồi lỗi từ backend không phải JSON hợp lệ.",
      request_id: null,
      retryAfterSeconds,
    });
  }
  return new ApiError({
    kind: "http",
    status,
    code: typeof body.code === "string" ? body.code : fallbackCodeForStatus(status),
    message: typeof body.message === "string" ? body.message : "Backend trả lỗi HTTP " + status + ".",
    request_id: typeof body.request_id === "string" ? body.request_id : null,
    retryAfterSeconds,
  });
}

async function readJson(response: Response): Promise<unknown | null> {
  const text = await response.text();
  if (text === "") {
    return null;
  }
  try {
    return JSON.parse(text) as unknown;
  } catch {
    return null;
  }
}

// Hàm request duy nhất của client API. Ném ApiError cho mọi thất bại.
// Response 204 hoặc body rỗng trả về undefined.
export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const url = resolveFileUrl(path);
  let response: Response;
  try {
    response = await fetch(url, {
      method: options.method ?? "GET",
      headers: buildHeaders(options),
      body: buildBody(options.body),
      signal: options.signal,
    });
  } catch {
    throw networkError();
  }

  if (!response.ok) {
    const body = (await readJson(response)) as ErrorBody | null;
    throw httpErrorFromResponse(response.status, response.headers, body);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  const parsed = await readJson(response);
  if (parsed === null) {
    throw new ApiError({
      kind: "invalid_body",
      status: response.status,
      code: "invalid_body",
      message: "Phản hồi thành công từ backend không phải JSON hợp lệ.",
      request_id: null,
      retryAfterSeconds: null,
    });
  }
  return parsed as T;
}

// Ghép đường dẫn tương đối (ví dụ "/uploads/tailieu.pdf") với origin backend
// để mở bằng liên kết thông thường, cùng site với cookie phiên /uploads/.
export function resolveFileUrl(path: string): string {
  const normalized = path.startsWith("/") ? path : "/" + path;
  return getApiOrigin() + normalized;
}
