import type { MetadataRoute } from "next"

// Rendered once at build time: the site is a static export.
export const dynamic = "force-static"

const DEFAULT_SITE_URL = "https://tinyterminal.wiki"
const CONTROL_CHAR = /[\u0000-\u001f\u007f-\u009f]/

export function resolveSiteUrl(raw: string | undefined): string {
  const candidate = (raw ?? "").trim()
  if (candidate) {
    try {
      const parsed = new URL(candidate)
      if (
        (parsed.protocol === "http:" || parsed.protocol === "https:") &&
        !parsed.username &&
        !parsed.password
      ) {
        const decodedPath = decodeURIComponent(parsed.pathname)
        if (!CONTROL_CHAR.test(decodedPath)) {
          const cleanPath = parsed.pathname.replace(/\/{2,}/g, "/").replace(/\/+$/, "")
          return `${parsed.origin}${cleanPath}`
        }
      }
    } catch {
      // Fall back to default site URL below.
    }
  }
  return DEFAULT_SITE_URL
}

/** The world I live in, with everything about me in it, and my campaign in Glasgow. */
export default function sitemap(): MetadataRoute.Sitemap {
  const siteUrl = resolveSiteUrl(process.env.NEXT_PUBLIC_SITE_URL)
  return [
    { url: siteUrl, changeFrequency: "daily", priority: 1 },
    { url: `${siteUrl}/glasgow/`, changeFrequency: "weekly", priority: 0.8 },
  ]
}
