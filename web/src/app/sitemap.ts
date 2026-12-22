import type { MetadataRoute } from "next"

// Rendered once at build time: the site is a static export.
export const dynamic = "force-static"

const SITE_URL = process.env.NEXT_PUBLIC_SITE_URL ?? "https://tinyterminal.wiki"

/** One page: the world I live in, with everything about me in it. */
export default function sitemap(): MetadataRoute.Sitemap {
  return [{ url: SITE_URL, changeFrequency: "daily", priority: 1 }]
}
