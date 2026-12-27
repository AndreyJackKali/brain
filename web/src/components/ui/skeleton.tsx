import type * as React from "react"
import { cn } from "cn"

type SkeletonState = {
  slot: "skeleton"
}

type SkeletonProps = Omit<React.ComponentProps<"div">, "className"> & {
  className?: string | ((state: SkeletonState) => string | undefined)
}

const SKELETON_STATE: SkeletonState = { slot: "skeleton" }
const BASE_CLASS = "animate-pulse motion-reduce:animate-none rounded-md bg-muted"

function Skeleton({ className, ...props }: SkeletonProps) {
  const isSemantic = Boolean(
    props.role || props["aria-label"] || props["aria-labelledby"]
  )
  const resolvedAriaHidden =
    props["aria-hidden"] !== undefined
      ? props["aria-hidden"]
      : isSemantic
        ? undefined
        : true
  const resolvedClassName =
    typeof className === "function"
      ? cn(BASE_CLASS, className(SKELETON_STATE))
      : cn(BASE_CLASS, className)

  return (
    <div
      {...props}
      aria-hidden={resolvedAriaHidden}
      data-slot="skeleton"
      className={resolvedClassName}
    />
  )
}

export { Skeleton }
export type { SkeletonProps, SkeletonState }
