import type { MetadataRoute } from "next"

// Rendered once at build time: the site is a static export.
export const dynamic = "force-static"

const DEFAULT_SITE_URL = "https://tinyterminal.wiki"

function resolveSiteUrl(raw: string | undefined): string {
  const candidate = (raw ?? "").trim()
  if (candidate) {
    try {
      const parsed = new URL(candidate)
      if (parsed.protocol === "http:" || parsed.protocol === "https:") {
        return `${parsed.origin}${parsed.pathname.replace(/\/+$/, "")}`
      }
    } catch {
      // Fall back to default site URL below.
    }
  }
  return DEFAULT_SITE_URL
}

const SITE_URL = resolveSiteUrl(process.env.NEXT_PUBLIC_SITE_URL)

/** The world I live in, with everything about me in it, and my campaign in Glasgow. */
export default function sitemap(): MetadataRoute.Sitemap {
  return [
    { url: SITE_URL, changeFrequency: "daily", priority: 1 },
    { url: `${SITE_URL}/glasgow/`, changeFrequency: "weekly", priority: 0.8 },
  ]
}
