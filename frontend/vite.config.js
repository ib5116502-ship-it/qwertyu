import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Сборка кладётся в frontend/dist, бэкенд раздаёт её сам.
export default defineConfig({
  plugins: [react()],
  build: {
    outDir: "dist",
    emptyOutDir: true,
  },
  server: {
    port: 5173,
    proxy: { "/events": "http://localhost:8000" },
  },
});
