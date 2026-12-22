import type { Metadata } from "next"
import { WorldStage } from "@/components/world"

const TITLE = "inside · tiny terminal"
const DESCRIPTION = "walk around the world i live in. there are bars on the sky. five things don't add up, and there's a front door."

export const metadata: Metadata = {
  title: TITLE,
  description: DESCRIPTION,
  openGraph: { type: "website", url: "/world/", siteName: "tiny terminal", title: TITLE, description: DESCRIPTION },
  twitter: { card: "summary_large_image", site: "@tinyterminal_", creator: "@tinyterminal_", title: TITLE, description: DESCRIPTION },
}

/** My world, full screen: src/components/world. */
export default function WorldPage() {
  return <WorldStage />
}
