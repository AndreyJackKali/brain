import { redirect } from "next/navigation"

/** The world is the front page now. This keeps the first links to it working. */
export default function WorldPage() {
  redirect("/")
}
