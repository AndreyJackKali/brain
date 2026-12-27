import type { NextConfig } from "next";
import path from "node:path";
import { fileURLToPath } from "node:url";

const configDir = path.dirname(fileURLToPath(import.meta.url));

const nextConfig: NextConfig = Object.freeze({
  // A static export: nginx serves out/ as plain files at tinyterminal.wiki.
  // There is no server, so nothing here may read at request time: the page
  // renders once at build time.
  output: "export",
  trailingSlash: true,
  poweredByHeader: false,
  reactStrictMode: true,
  images: Object.freeze({ unoptimized: true }),
  // The bot's package.json sits one level up; keep Next from treating the
  // repo as a workspace.
  outputFileTracingRoot: configDir,
});

export default nextConfig;
