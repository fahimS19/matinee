import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Vitest reads this file too; its default "node" environment is enough because
// the tests render to an HTML string (no browser DOM needed).
export default defineConfig({
  plugins: [react()],
  server: {
    // Local dev only: forward each API prefix to the service running from
    // source (ports in docs/WORKFLOW.md). No path rewrite, because every
    // service serves its full /api/... prefix, exactly like behind the Gateway.
    proxy: {
      "/api/users": "http://localhost:8081",
      "/api/catalog": "http://localhost:8082",
      "/api/booking": "http://localhost:8084",
    },
  },
});
