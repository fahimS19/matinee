import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Vitest reads this file too; its default "node" environment is enough because
// the test renders to an HTML string (no browser DOM needed).
export default defineConfig({
  plugins: [react()],
});
