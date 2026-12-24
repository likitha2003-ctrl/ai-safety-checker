import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // While developing, `npm run dev` serves the pages and the backend answers /api.
  server: { proxy: { "/api": "http://127.0.0.1:8080" } },
});
