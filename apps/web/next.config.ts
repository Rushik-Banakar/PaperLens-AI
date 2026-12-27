import type { NextConfig } from "next";

// Read when the app is built. The Docker build sets it (see docker-compose.yml).
const API_URL = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  // Produces a small, self-contained server for the Docker image.
  output: "standalone",
  poweredByHeader: false,
  experimental: {
    // Importing from arXiv can take longer than the usual 30 seconds.
    proxyTimeout: 120_000,
    // Next.js cuts uploads off after 10 MB. Let ours through: FastAPI checks the real limit.
    proxyClientMaxBodySize: "30mb",
  },
  headers: async () => [
    {
      source: "/:path*",
      headers: [
        // Other websites cannot show this one inside a frame, to trick people into clicking.
        { key: "Content-Security-Policy", value: "frame-ancestors 'none'" },
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
      ],
    },
  ],
  // The browser only talks to this site, so the login cookies stay first-party.
  rewrites: async () => [{ source: "/api/v1/:path*", destination: `${API_URL}/api/v1/:path*` }],
};

export default nextConfig;
