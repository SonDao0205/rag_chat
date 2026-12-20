import { Navigate, Route, Routes } from "react-router";
import { DocumentsPage } from "../admin/documents/DocumentsPage";
import { UsersPage } from "../admin/users/UsersPage";
import { ChangePasswordPage } from "../auth/ChangePasswordPage";
import { LandingRedirect, RequireAuth, RequireRole } from "../auth/guards";
import { LoginPage } from "../auth/LoginPage";
import { ChatPage } from "../chat";
import { getAdminRoutes, getChatRoutes } from "./features";
import { AdminLayout } from "./layouts/AdminLayout";
import { ChatLayout } from "./layouts/ChatLayout";
import { LoginLayout } from "./layouts/LoginLayout";

// Router lõi dựng ba khung bố cục. Màn của P1 nằm trong auth và admin/users.
// Route tính năng khác lấy từ registry features.ts.
export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginLayout />}>
        <Route index element={<LoginPage />} />
      </Route>
      <Route path="/change-password" element={<ChangePasswordPage />} />
      <Route path="/" element={<LandingRedirect />} />
      <Route
        path="/admin"
        element={
          <RequireRole role="admin">
            <AdminLayout />
          </RequireRole>
        }
      >
        <Route index element={<Navigate to="users" replace />} />
        <Route path="users" element={<UsersPage />} />
        <Route path="documents" element={<DocumentsPage />} />
        {getAdminRoutes().map((route) => (
          <Route key={route.path} path={route.path} element={route.element} />
        ))}
      </Route>
      <Route
        path="/chat"
        element={
          <RequireAuth>
            <ChatLayout />
          </RequireAuth>
        }
      >
        <Route index element={<ChatPage />} />
        {getChatRoutes().map((route) => (
          <Route key={route.path} path={route.path} element={route.element} />
        ))}
      </Route>
      <Route path="*" element={<Navigate to="/login" replace />} />
    </Routes>
  );
}
