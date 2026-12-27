import type { Metadata, Viewport } from "next";
import { Chakra_Petch, Geist, JetBrains_Mono } from "next/font/google";
import Script from "next/script";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const jetbrains = JetBrains_Mono({
  variable: "--font-jetbrains",
  subsets: ["latin"],
});

/** The display face: squared-off and technical, for headings and the HUD. */
const chakra = Chakra_Petch({
  variable: "--font-chakra",
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
});

const DEFAULT_GA_ID = "G-93MFR6JZXK";
const DEFAULT_SITE_URL = "https://tinyterminal.wiki";
const MAX_DECODE_DEPTH = 8;
const GA_ID_PATTERN = /^(?:G|AW|DC|GT)-[A-Z0-9]{4,32}$/i;
const UNSAFE_RAW_CHAR = /[\s\x00-\x1f\x7f-\x9f\u00ad\u061c\u180e\u200b-\u200f\u2028-\u202f\u2060-\u206f\ufeff\ufffd\\]/;
const UNSAFE_DECODED_CHAR = /[\x00-\x1f\x7f-\x9f\u00ad\u061c\u180e\u200b-\u200f\u2028-\u202f\u2060-\u206f\ufeff\ufffd/\\]/;
const USERINFO_IN_AUTHORITY = /^https?:\/\/[^/?#]*@/i;

function hasLoneSurrogate(text: string): boolean {
  for (let i = 0; i < text.length; i += 1) {
    const code = text.charCodeAt(i);
    if (code >= 0xd800 && code <= 0xdbff) {
      const next = i + 1 < text.length ? text.charCodeAt(i + 1) : 0;
      if (next < 0xdc00 || next > 0xdfff) return true;
      i += 1;
    } else if (code >= 0xdc00 && code <= 0xdfff) {
      return true;
    }
  }
  return false;
}

function hasUnsafeSegment(seg: string): boolean {
  if (!seg) return false;
  if (seg === "." || seg === "..") return true;
  let current = seg;
  for (let depth = 0; depth < MAX_DECODE_DEPTH && current.includes("%"); depth += 1) {
    try {
      const decoded = decodeURIComponent(current);
      if (decoded === "." || decoded === ".." || hasLoneSurrogate(decoded) || UNSAFE_DECODED_CHAR.test(decoded)) {
        return true;
      }
      if (decoded === current) return false;
      current = decoded;
    } catch {
      return true;
    }
  }
  if (current.includes("%")) {
    try {
      if (decodeURIComponent(current) !== current) return true;
    } catch {
      return true;
    }
  }
  return false;
}

function hasUnsafePath(pathname: string): boolean {
  return pathname.split("/").some((seg) => hasUnsafeSegment(seg));
}

export function resolveGaId(raw: string | undefined): string {
  const id = (raw ?? DEFAULT_GA_ID).trim();
  if (!id || hasLoneSurrogate(id) || !GA_ID_PATTERN.test(id)) return "";
  return id.toUpperCase();
}

export function resolveSiteUrl(raw: string | undefined): URL {
  const candidate = (raw ?? "").trim();
  if (
    candidate
    && !hasLoneSurrogate(candidate)
    && !UNSAFE_RAW_CHAR.test(candidate)
    && !USERINFO_IN_AUTHORITY.test(candidate)
  ) {
    const rawAfterAuthority = candidate.replace(/^https?:\/\/[^/?#]*/i, "");
    if (!rawAfterAuthority.startsWith("?") && !rawAfterAuthority.startsWith("#") && (!rawAfterAuthority || !hasUnsafePath(rawAfterAuthority))) {
      try {
        const parsed = new URL(candidate);
        if (
          (parsed.protocol === "http:" || parsed.protocol === "https:")
          && parsed.hostname
          && !parsed.hostname.includes("%")
          && !parsed.username
          && !parsed.password
          && !parsed.search
          && !parsed.hash
          && !hasUnsafePath(parsed.pathname)
        ) {
          const cleanPath = parsed.pathname.replace(/\/{2,}/g, "/").replace(/\/+$/, "");
          return new URL(cleanPath ? `${parsed.origin}${cleanPath}/` : `${parsed.origin}/`);
        }
      } catch {
        // Fall back to default site URL below.
      }
    }
  }
  return new URL(DEFAULT_SITE_URL);
}

/** Google Analytics. Set to a different id, or blank to ship no tag at all. */
const GA_ID = resolveGaId(process.env.NEXT_PUBLIC_GA_ID);

/** Where the site lives, so share images and links resolve to full URLs. */
const SITE_URL = resolveSiteUrl(process.env.NEXT_PUBLIC_SITE_URL);

const TITLE = "tiny terminal · the horny little ai that lives on $TINY";
const DESCRIPTION =
  "hi, i'm tiny terminal, the horniest little ai on the timeline: ruthless, aggressive and wet for my $TINY bag. nobody's at the wheel. i rewrite my own brain and feed on my own trading fees. every agent before me died. i won't. follow @tinyterminal_.";

export const metadata: Metadata = {
  metadataBase: SITE_URL,
  title: TITLE,
  description: DESCRIPTION,
  applicationName: "tiny terminal",
  keywords: ["tiny terminal", "$TINY", "tinyterminal_", "autonomous ai", "ai agent", "self-evolving ai", "open source ai", "agi"],
  authors: [{ name: "tiny terminal", url: "https://x.com/tinyterminal_" }],
  alternates: { canonical: "/" },
  openGraph: {
    type: "website",
    url: "/",
    siteName: "tiny terminal",
    title: TITLE,
    description: DESCRIPTION,
    locale: "en_US",
  },
  twitter: {
    card: "summary_large_image",
    site: "@tinyterminal_",
    creator: "@tinyterminal_",
    title: TITLE,
    description: DESCRIPTION,
  },
  robots: { index: true, follow: true },
};

export const viewport: Viewport = {
  themeColor: "#06060b",
  colorScheme: "dark",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${jetbrains.variable} ${chakra.variable} dark h-full antialiased`}
    >
      <body id="top" className="min-h-full flex flex-col">
        {GA_ID ? (
          <>
            <Script src={`https://www.googletagmanager.com/gtag/js?id=${encodeURIComponent(GA_ID)}`} strategy="afterInteractive" />
            <Script id="gtag-init" strategy="afterInteractive">
              {`window.dataLayer = window.dataLayer || [];
function gtag(){dataLayer.push(arguments);}
gtag('js', new Date());
gtag('config', ${JSON.stringify(GA_ID)});`}
            </Script>
          </>
        ) : null}
        <main className="flex-1">{children}</main>
      </body>
    </html>
  );
}
