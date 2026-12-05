import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const API = process.env.API_URL || "http://127.0.0.1:8000";
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/salud": API,
      "/historial": API,
      "/monitor": API,
      "/ficha": API,
      "/estimar": API,
      "/predecir": API,
      "/demo": API,
      "/ws": { target: API.replace("http", "ws"), ws: true },
    },
  },
});
