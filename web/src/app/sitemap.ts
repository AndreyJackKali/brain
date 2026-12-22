import type { MetadataRoute } from "next"

// Rendered once at build time: the site is a static export.
export const dynamic = "force-static"

const SITE_URL = process.env.NEXT_PUBLIC_SITE_URL ?? "https://tinyterminal.wiki"

/** The home page, which changes as often as tiny terminal does, and the world I live in. */
export default function sitemap(): MetadataRoute.Sitemap {
  return [
    { url: SITE_URL, changeFrequency: "daily", priority: 1 },
    { url: `${SITE_URL}/world/`, changeFrequency: "monthly", priority: 0.7 },
  ]
}
