import type { MetadataRoute } from "next"

// Rendered once at build time: the site is a static export.
export const dynamic = "force-static"

const SITE_URL = process.env.NEXT_PUBLIC_SITE_URL ?? "https://tinyterminal.wiki"

/** The world I live in, with everything about me in it, and my campaign in Glasgow. */
export default function sitemap(): MetadataRoute.Sitemap {
  return [
    { url: SITE_URL, changeFrequency: "daily", priority: 1 },
    { url: `${SITE_URL}/glasgow/`, changeFrequency: "weekly", priority: 0.8 },
  ]
}
