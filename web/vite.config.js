import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// BASE lets the build live in a sub-folder, e.g. BASE=/bbc-ma/prototype/ npm run build
export default defineConfig({
  base: process.env.BASE || "/",
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8000",
      "/uploads": "http://127.0.0.1:8000",
    },
  },
});
