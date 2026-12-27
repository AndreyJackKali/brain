import type { Metadata } from "next"
import Link from "next/link"
import { redirect } from "next/navigation"

export const metadata: Metadata = {
  alternates: { canonical: "/" },
  robots: { index: false, follow: true },
}

/** The world is the front page now. This keeps the first links to it working. */
export default function WorldPage() {
  redirect("/")
  return (
    <main>
      <p>
        <Link href="/">Continue to tiny terminal</Link>
      </p>
    </main>
  )
}
