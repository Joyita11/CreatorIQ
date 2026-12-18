import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0",
    port: 5173,
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
        configure: (proxy) => {
          proxy.on("error", (error, _request, response) => {
            if (response.headersSent) return response.end();
            response.writeHead(502, { "Content-Type": "application/json" });
            response.end(JSON.stringify({
              detail: `The API proxy cannot reach localhost:8000 (${error.code || "connection error"}). Start the backend and retry.`,
            }));
          });
        },
      },
    },
  },
});
