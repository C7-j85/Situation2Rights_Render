import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

// In development the Vite server forwards /api, /admin and /health to the FastAPI backend.
// Override the target with VITE_BACKEND_URL (default http://127.0.0.1:8000).
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const target = env.VITE_BACKEND_URL || "http://127.0.0.1:8000";
  const proxy = { target, changeOrigin: true, timeout: 300000, proxyTimeout: 300000 };
  return {
    plugins: [react()],
    server: { port: 5173, host: "127.0.0.1", proxy: { "/api": proxy, "/admin": proxy, "/health": proxy } },
    preview: { port: 4173, host: "127.0.0.1", proxy: { "/api": proxy, "/admin": proxy, "/health": proxy } },
  };
});
