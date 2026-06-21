/// <reference types="vitest/config" />
import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

// Dev: proxy /api and /admin to Django so the session cookie + CSRF behave
// same-origin (MS9.5 §6). Production serves the built bundle from Django.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": "http://localhost:8000",
      "/admin": "http://localhost:8000",
      "/static": "http://localhost:8000",
      "/media": "http://localhost:8000",
    },
  },
  build: {
    // Emitted into Django's static tree in MS10; kept local for now.
    outDir: "dist",
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
  },
});
