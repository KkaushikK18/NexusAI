import type { NextConfig } from "next";
const config: NextConfig = {
  // Allow both bounded gateway attempts to finish before the rewrite times out.
  experimental: { proxyTimeout: 75000 },
  async rewrites() {
    const api = process.env.NEXUS_API_URL ?? "http://127.0.0.1:8001";
    return [{ source: "/api/v1/:path*", destination: `${api}/api/v1/:path*` }];
  },
};
export default config;
