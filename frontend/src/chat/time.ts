import type { SessionSummary } from "./api";

// Nhóm theo ngày Việt Nam (UTC+7, không có giờ mùa hè).
const VN_OFFSET_MS = 7 * 60 * 60 * 1000;
const DAY_MS = 24 * 60 * 60 * 1000;

function vnDayNumber(ms: number): number {
  return Math.floor((ms + VN_OFFSET_MS) / DAY_MS);
}

export type SessionGroupId = "today" | "yesterday" | "week" | "older";

const GROUP_LABELS: Record<SessionGroupId, string> = {
  today: "Hôm nay",
  yesterday: "Hôm qua",
  week: "7 ngày qua",
  older: "Cũ hơn",
};

const GROUP_ORDER: SessionGroupId[] = ["today", "yesterday", "week", "older"];

export function groupOf(iso: string, now: number): SessionGroupId {
  const at = Date.parse(iso);
  if (!Number.isFinite(at)) {
    return "older";
  }
  const diff = vnDayNumber(now) - vnDayNumber(at);
  if (diff <= 0) {
    return "today";
  }
  if (diff === 1) {
    return "yesterday";
  }
  if (diff <= 7) {
    return "week";
  }
  return "older";
}

export interface SessionGroup {
  id: SessionGroupId;
  label: string;
  items: SessionSummary[];
}

export function groupSessions(items: SessionSummary[], now: number): SessionGroup[] {
  const sorted = [...items].sort((a, b) => Date.parse(b.updated_at) - Date.parse(a.updated_at));
  return GROUP_ORDER.map((id) => ({
    id,
    label: GROUP_LABELS[id],
    items: sorted.filter((item) => groupOf(item.updated_at, now) === id),
  })).filter((group) => group.items.length > 0);
}

// HH:mm theo giờ Việt Nam.
export function formatClock(iso: string): string {
  const at = Date.parse(iso);
  if (!Number.isFinite(at)) {
    return "";
  }
  const shifted = new Date(at + VN_OFFSET_MS);
  return String(shifted.getUTCHours()).padStart(2, "0") + ":" + String(shifted.getUTCMinutes()).padStart(2, "0");
}
