import type { NextConfig } from "next";

const config: NextConfig = {
  output: "export",
  poweredByHeader: false,
  devIndicators: false,
  reactStrictMode: true,
  images: { unoptimized: true },
  experimental: { cpus: 1 },
  generateBuildId: async () => "john-local",
};

export default config;
