import type { ReactNode } from "react";

// Điểm đăng ký tính năng. Tính năng P1–P3 khai báo route và mục điều hướng
// tại đây (hoặc gọi registerFeature lúc khởi tạo) mà không sửa router lõi.
export interface FeatureRoute {
  // Đường dẫn tương đối trong khung, ví dụ "users" nằm dưới /admin.
  path: string;
  element: ReactNode;
}

export interface FeatureNavItem {
  label: string;
  to: string;
}

export interface Feature {
  id: string;
  adminRoutes?: FeatureRoute[];
  adminNav?: FeatureNavItem[];
  chatRoutes?: FeatureRoute[];
}

const registered: Feature[] = [];

export function registerFeature(feature: Feature): void {
  if (registered.some((existing) => existing.id === feature.id)) {
    throw new Error("Tính năng đã đăng ký: " + feature.id);
  }
  registered.push(feature);
}

export function getAdminRoutes(): FeatureRoute[] {
  return registered.flatMap((feature) => feature.adminRoutes ?? []);
}

export function getAdminNavItems(): FeatureNavItem[] {
  return registered.flatMap((feature) => feature.adminNav ?? []);
}

export function getChatRoutes(): FeatureRoute[] {
  return registered.flatMap((feature) => feature.chatRoutes ?? []);
}

// Chỉ dùng trong test để cô lập registry giữa các ca.
export function resetFeatures(): void {
  registered.length = 0;
}
