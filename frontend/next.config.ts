import type { NextConfig } from "next";

const apiOrigin = process.env.VERIFORGE_API_ORIGIN ?? "http://127.0.0.1:8000";
const parsedOrigin = new URL(apiOrigin);

if (
  parsedOrigin.protocol !== "http:" ||
  !["127.0.0.1", "localhost"].includes(parsedOrigin.hostname) ||
  parsedOrigin.port !== "8000"
) {
  throw new Error("VERIFORGE_API_ORIGIN must point to the local API at 127.0.0.1:8000");
}

const nextConfig: NextConfig = {
  devIndicators: false,
  async rewrites() {
    return [
      {
        source: "/api/v1/:path*",
        destination: `${parsedOrigin.origin}/api/v1/:path*`,
      },
    ];
  },
};

export default nextConfig;
