import { request } from "../../app/api/client";
import type { Role } from "../../auth/session";

export type JobStatus = "queued" | "processing" | "ready" | "failed";
export type PublishStatus = "published" | "draft" | string;

export interface DocumentVersionSummary {
  version: string;
  version_id: string;
  effective_date: string;
  expires_on: string | null;
  cohorts: string[];
  retrievable: boolean;
  file_url: string;
}

export interface LatestJob {
  job_id: string;
  status: JobStatus;
  queue_position: number | null;
}

export interface AdminDocument {
  doc_id: string;
  title: string;
  issuer: string;
  group_id: string;
  group_name: string;
  group_context_enabled: boolean;
  access_role: Role;
  context_enabled: boolean;
  status: string;
  current_version: DocumentVersionSummary | null;
  latest_job: LatestJob | null;
  updated_at: string;
}

export interface DocumentsList {
  items: AdminDocument[];
  total: number;
}

export interface DocumentGroup {
  group_id: string;
  name: string;
  context_enabled: boolean;
  document_count: number;
  context_document_count: number;
  created_at: string;
  updated_at: string;
}

export interface DocumentVersion {
  version: string;
  version_id: string;
  effective_date: string;
  expires_on: string | null;
  cohorts: string[];
  publish_status: PublishStatus;
  retrievable: boolean;
  file_hash: string;
  file_url: string;
  job_id: string | null;
  created_at: string;
}

export interface VersionsResponse {
  doc_id: string;
  group_id: string;
  access_role: Role;
  context_enabled: boolean;
  items: DocumentVersion[];
}

export interface JobState {
  job_id: string;
  status: JobStatus;
  queue_position: number | null;
  doc_id: string;
  version: string;
  version_id?: string;
  chunk_count?: number;
  error?: { code: string; message: string };
}

// POST /documents: 202 khi nhận tác vụ (status queued hoặc processing nếu đã chạy),
// 200 với status ready khi nội dung đã nạp trước đó.
export interface UploadResult extends JobState {
  file_url?: string;
}

export interface UpdateDocumentInput {
  group_id: string;
  access_role: Role;
  context_enabled: boolean;
}

export interface UpdateVersionInput {
  title: string;
  cohorts: string[];
  effective_date: string;
  expires_on: string | null;
}

export interface UploadInput {
  file: File;
  doc_id: string;
  version: string;
  title: string;
  issuer: string;
  group_id: string;
  access_role: Role;
  context_enabled: boolean;
  cohorts: string[];
  effective_date: string;
  expires_on: string | null;
  source_note: string;
}

export interface DocumentStats {
  total: number;
  by_format: { pdf: number; docx: number; txt: number };
  chunks: number;
  indexed: number;
  indexed_ratio: number;
  context_documents: number;
  context_groups: number;
}

export interface StatsResponse {
  documents: DocumentStats;
  daily: { items: Array<{ stat_date: string; questions: number }> };
}

// documents.list 1.0.0
export async function listDocuments(): Promise<DocumentsList> {
  return request<DocumentsList>("/documents");
}

// documents.versions_list 1.0.0
export async function listVersions(docId: string): Promise<VersionsResponse> {
  return request<VersionsResponse>("/documents/" + encodeURIComponent(docId) + "/versions");
}

// documents.upload 1.0.0: multipart, cohorts gửi dạng chuỗi JSON.
export async function uploadDocument(input: UploadInput): Promise<UploadResult> {
  const body = new FormData();
  body.append("file", input.file);
  body.append("doc_id", input.doc_id);
  body.append("version", input.version);
  body.append("title", input.title);
  body.append("issuer", input.issuer);
  body.append("group_id", input.group_id);
  body.append("access_role", input.access_role);
  body.append("context_enabled", input.context_enabled ? "true" : "false");
  body.append("cohorts", JSON.stringify(input.cohorts));
  body.append("effective_date", input.effective_date);
  if (input.expires_on !== null) {
    body.append("expires_on", input.expires_on);
  }
  if (input.source_note !== "") {
    body.append("source_note", input.source_note);
  }
  return request<UploadResult>("/documents", { method: "POST", body });
}

// documents.job_status 1.0.0
export async function getJob(jobId: string): Promise<JobState> {
  return request<JobState>("/documents/jobs/" + encodeURIComponent(jobId));
}

// documents.update 1.0.0
export async function updateDocument(docId: string, input: UpdateDocumentInput): Promise<void> {
  await request<unknown>("/documents/" + encodeURIComponent(docId), { method: "PATCH", body: input });
}

// documents.version_update 1.0.0
export async function updateVersion(
  docId: string,
  version: string,
  input: UpdateVersionInput,
): Promise<void> {
  await request<unknown>(
    "/documents/" + encodeURIComponent(docId) + "/versions/" + encodeURIComponent(version),
    { method: "PATCH", body: input },
  );
}

// documents.delete 1.0.0: xóa vĩnh viễn, 204.
export async function deleteDocument(docId: string): Promise<void> {
  await request<void>("/documents/" + encodeURIComponent(docId), { method: "DELETE" });
}

// document_groups.list 1.0.0
export async function listGroups(): Promise<DocumentGroup[]> {
  const result = await request<{ items: DocumentGroup[] }>("/document-groups");
  return result.items;
}

// document_groups.create 1.0.0
export async function createGroup(name: string, contextEnabled: boolean): Promise<DocumentGroup> {
  return request<DocumentGroup>("/document-groups", {
    method: "POST",
    body: { name, context_enabled: contextEnabled },
  });
}

// document_groups.update 1.0.0
export async function updateGroup(
  groupId: string,
  patch: { name?: string; context_enabled?: boolean },
): Promise<DocumentGroup> {
  return request<DocumentGroup>("/document-groups/" + encodeURIComponent(groupId), {
    method: "PATCH",
    body: patch,
  });
}

// document_groups.delete 1.0.0: chỉ nhóm rỗng, 204.
export async function deleteGroup(groupId: string): Promise<void> {
  await request<void>("/document-groups/" + encodeURIComponent(groupId), { method: "DELETE" });
}

// admin.stats 1.0.0: chỉ admin gọi được.
export async function fetchStats(): Promise<StatsResponse> {
  return request<StatsResponse>("/admin/stats");
}
