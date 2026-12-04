import { Navigate, Route, Routes } from "react-router";
import { getAdminRoutes, getChatRoutes } from "./features";
import { AdminLayout } from "./layouts/AdminLayout";
import { ChatLayout } from "./layouts/ChatLayout";
import { LoginLayout } from "./layouts/LoginLayout";
import { Placeholder } from "./layouts/Placeholder";

// Router lõi chỉ dựng ba khung bố cục. Route tính năng lấy từ registry,
// không khai báo nghiệp vụ tại đây.
export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginLayout />}>
        <Route index element={<Placeholder title="Màn hình đăng nhập" />} />
      </Route>
      <Route path="/admin" element={<AdminLayout />}>
        <Route index element={<Navigate to="users" replace />} />
        <Route path="users" element={<Placeholder title="Quản lý người dùng" />} />
        <Route path="documents" element={<Placeholder title="Quản lý tài liệu" />} />
        {getAdminRoutes().map((route) => (
          <Route key={route.path} path={route.path} element={route.element} />
        ))}
      </Route>
      <Route path="/chat" element={<ChatLayout />}>
        <Route index element={<Placeholder title="Màn hình hỏi đáp" />} />
        {getChatRoutes().map((route) => (
          <Route key={route.path} path={route.path} element={route.element} />
        ))}
      </Route>
      <Route path="*" element={<Navigate to="/login" replace />} />
    </Routes>
  );
}
