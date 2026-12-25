import type { NextConfig } from "next";

// Read when the app is built. The Docker build sets it (see docker-compose.yml).
const API_URL = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  // Produces a small, self-contained server for the Docker image.
  output: "standalone",
  poweredByHeader: false,
  // The browser only talks to this site, so the login cookies stay first-party.
  rewrites: async () => [{ source: "/api/v1/:path*", destination: `${API_URL}/api/v1/:path*` }],
};

export default nextConfig;
