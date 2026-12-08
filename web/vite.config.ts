import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Dev: `plantsim serve <site.sqlite>` on :8000 for the API, `npm run dev` here for the app with hot reload.
export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
});
