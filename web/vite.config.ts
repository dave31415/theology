import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development the API runs separately (`uv run theo serve --reload`); Vite proxies to it.
export default defineConfig({
  plugins: [react()],
  // Two entries: the app (index.html) and a public page's pictures (src/pictures.tsx, served in a
  // frame by /pub/<key>/picture/<n>, which finds its files in the manifest).
  build: {
    manifest: true,
    rollupOptions: { input: { main: "index.html", pictures: "src/pictures.tsx" } },
  },
  server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8000", "/pub": "http://127.0.0.1:8000" } },
});
