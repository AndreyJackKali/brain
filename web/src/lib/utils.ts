import { twMerge } from "cn"

export type ClassDictionary = Record<string, unknown>
export type ClassArray = readonly ClassValue[]
export type ClassValue = ClassArray | ClassDictionary | string | number | bigint | null | boolean | undefined

function collectClasses(value: ClassValue, out: string[], seen: WeakSet<object>): void {
  if (!value) return
  if (typeof value === "string") {
    const trimmed = value.trim()
    if (trimmed) out.push(trimmed)
    return
  }
  if (typeof value === "number") {
    if (Number.isFinite(value)) out.push(String(value))
    return
  }
  if (typeof value === "bigint") {
    out.push(String(value))
    return
  }
  if (typeof value !== "object") return
  if (Array.isArray(value)) {
    if (seen.has(value)) return
    seen.add(value)
    for (let i = 0; i < value.length; i++) {
      collectClasses(value[i] as ClassValue, out, seen)
    }
    seen.delete(value)
    return
  }
  const keys = Object.keys(value)
  for (let i = 0; i < keys.length; i++) {
    const key = keys[i]
    const trimmed = key.trim()
    if (trimmed && (value as ClassDictionary)[key]) {
      out.push(trimmed)
    }
  }
}

/** `cn`: join class names, resolving Tailwind conflicts without caching mutable object or array references. */
export function cn(...inputs: ClassValue[]): string {
  const parts: string[] = []
  const seen = new WeakSet<object>()
  for (let i = 0; i < inputs.length; i++) {
    collectClasses(inputs[i], parts, seen)
  }
  return parts.length === 0 ? "" : twMerge(parts.join(" "))
}
