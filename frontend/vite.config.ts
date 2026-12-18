import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "vitest/config";

// Thư mục hợp đồng ở gốc repo, worker-3 (P0-C) phát hành fixture vào đây.
const contractsDir = new URL("../contracts", import.meta.url).pathname;

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      "@contracts": contractsDir,
    },
  },
  server: {
    fs: {
      allow: [".."],
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/app/testing/setup.ts"],
    env: {
      VITE_API_ORIGIN: "http://localhost:8000",
    },
  },
});
