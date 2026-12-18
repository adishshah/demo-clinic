import path from "node:path";
import { defineConfig, type UserConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Local-first config: no platform-hosted plugins, so `yarn install` works offline-friendly
// on any laptop (the previous Emergent overlay/visual-edit plugins were removed on purpose).
const hotReloadDisabled = process.env.DISABLE_HOT_RELOAD === "true";

// Polling avoids inotify EMFILE errors on constrained hosts; harmless elsewhere.
if (!hotReloadDisabled) {
  process.env.CHOKIDAR_USEPOLLING = "true";
}

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: [
      { find: "@", replacement: path.resolve(__dirname, "./src") },
      // lucide 1.x dropped brand logos; src/lib/lucide-react.tsx restores them on top of the real package.
      { find: /^lucide-react$/, replacement: path.resolve(__dirname, "./src/lib/lucide-react.tsx") },
      { find: "lucide-react-upstream", replacement: path.resolve(__dirname, "./node_modules/lucide-react") },
      // recharts 3's Tooltip callback types reject common annotations; src/lib/recharts.tsx adapts them.
      { find: /^recharts$/, replacement: path.resolve(__dirname, "./src/lib/recharts.tsx") },
      { find: "recharts-upstream", replacement: path.resolve(__dirname, "./node_modules/recharts") },
    ],
  },
  optimizeDeps: {
    include: [
      "@base-ui/react/button", "@base-ui/react/checkbox", "@base-ui/react/dialog",
      "@base-ui/react/input", "@base-ui/react/menu", "@base-ui/react/merge-props",
      "@base-ui/react/popover", "@base-ui/react/select", "@base-ui/react/tabs",
      "@base-ui/react/use-render", "@tanstack/react-query", "class-variance-authority",
      "clsx", "date-fns", "@icons-pack/react-simple-icons", "lucide-react-upstream",
      "motion/react", "next-themes", "react", "react-day-picker", "react-dom/client",
      "react-is", "react-router-dom", "recharts-upstream", "sonner", "tailwind-merge",
    ],
  },
  server: {
    host: true,
    port: 3000,
    allowedHosts: true,
    hmr: hotReloadDisabled ? false : undefined,
    watch: hotReloadDisabled ? null : { usePolling: true, interval: 300 },
    // The /api proxy convention: frontend code calls relative /api/*, never an absolute backend URL.
    proxy: {
      "/api": { target: "http://localhost:8001", changeOrigin: true },
    },
  },
} satisfies UserConfig);
