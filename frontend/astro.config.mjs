// @ts-check
import { defineConfig } from "astro/config";

const backend = "http://127.0.0.1:8000";

export default defineConfig({
  output: "static",
  server: { host: "localhost", port: 4321 },
  devToolbar: { enabled: false },
  build: { inlineStylesheets: "never" },
  vite: {
    server: {
      proxy: {
        "/api": { target: backend, changeOrigin: true },
        "/ws": { target: backend, changeOrigin: true, ws: true },
      },
    },
  },
});
