import { Outlet } from "react-router";

// Khung hỏi đáp. P3 gắn màn hình chat vào Outlet.
export function ChatLayout() {
  return (
    <div className="chat-layout">
      <header>RAG PTIT · Hỏi đáp</header>
      <main aria-label="Hỏi đáp">
        <Outlet />
      </main>
    </div>
  );
}
