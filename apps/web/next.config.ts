import type { NextConfig } from "next";
const config: NextConfig = {
  poweredByHeader: false,
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          {
            key: "Content-Security-Policy",
            value: "frame-ancestors 'none'; object-src 'none'; base-uri 'self'",
          },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "no-referrer" },
          {
            key: "Permissions-Policy",
            value: "camera=(), microphone=(), geolocation=()",
          },
        ],
      },
      {
        source: "/api/v1/:path*",
        headers: [{ key: "Cache-Control", value: "private, no-store" }],
      },
    ];
  },
  // Allow both bounded gateway attempts to finish before the rewrite times out.
  experimental: { proxyTimeout: 75000 },
  async rewrites() {
    const api = process.env.NEXUS_API_URL ?? "http://127.0.0.1:8001";
    return [
      { source: "/api/v1/:path*", destination: `${api}/api/v1/:path*` },
      { source: "/ready", destination: `${api}/ready` },
      { source: "/live", destination: `${api}/live` },
      { source: "/health", destination: `${api}/health` },
    ];
  },
};
export default config;
