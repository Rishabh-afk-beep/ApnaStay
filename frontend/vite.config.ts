import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";

// Vercel serves 404.html with a real 404 status for paths vercel.json does not rewrite
const notFoundPage: Plugin = {
  name: "not-found-page",
  enforce: "post",
  generateBundle(_options, bundle) {
    const index = bundle["index.html"];
    if (index?.type === "asset") {
      this.emitFile({ type: "asset", fileName: "404.html", source: index.source });
    }
  },
};

export default defineConfig({
  plugins: [
    react(),
    notFoundPage,
    VitePWA({
      registerType: "prompt",
      includeAssets: ["icon.svg"],
      manifest: {
        name: "NearMyColleges",
        short_name: "NearMyColleges",
        description: "Find your next place near campus without the broker chaos.",
        theme_color: "#0f172a",
        background_color: "#0f172a",
        display: "standalone",
        icons: [
          {
            src: "/icon.svg",
            sizes: "192x192 512x512",
            type: "image/svg+xml",
            purpose: "any maskable"
          }
        ]
      }
    })
  ],
  server: {
    port: 5173,
    host: true,
    headers: {
      "Cross-Origin-Opener-Policy": "unsafe-none",
    },
  },
});
