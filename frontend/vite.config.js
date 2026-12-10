import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: { port: 5173 },
  build: {
    // three.js is ~700 kB on its own; keep it (and React) in separate, long-cacheable chunks
    chunkSizeWarningLimit: 800,
    rollupOptions: {
      output: { manualChunks: { three: ["three"], react: ["react", "react-dom"] } },
    },
  },
});
