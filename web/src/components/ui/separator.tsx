"use client"

import { Separator as SeparatorPrimitive } from "@base-ui/react/separator"
import { cn } from "cn"

const BASE_CLASS =
  "shrink-0 bg-border data-horizontal:h-px data-horizontal:w-full data-vertical:w-px data-vertical:self-stretch"

type SeparatorProps = SeparatorPrimitive.Props & {
  decorative?: boolean
}

function resolveOrientation(
  orientation: SeparatorPrimitive.Props["orientation"]
): "horizontal" | "vertical" {
  return orientation === "vertical" ? "vertical" : "horizontal"
}

function Separator({
  className,
  orientation = "horizontal",
  decorative = false,
  render,
  ...props
}: SeparatorProps) {
  const resolvedOrientation = resolveOrientation(orientation)
  const resolvedClassName =
    typeof className === "function"
      ? (state: SeparatorPrimitive.State) => cn(BASE_CLASS, className(state))
      : cn(BASE_CLASS, className)

  if (decorative) {
    return (
      <SeparatorPrimitive
        {...props}
        data-slot="separator"
        orientation={resolvedOrientation}
        className={resolvedClassName}
        role="none"
        render={
          render ??
          ((renderProps) => {
            const safeDomProps = { ...(renderProps as Record<string, unknown>) }
            delete safeDomProps["aria-orientation"]
            return <div {...(safeDomProps as React.ComponentProps<"div">)} />
          })
        }
      />
    )
  }

  return (
    <SeparatorPrimitive
      {...props}
      data-slot="separator"
      orientation={resolvedOrientation}
      className={resolvedClassName}
      render={render}
    />
  )
}

export { Separator }
export type { SeparatorProps }
