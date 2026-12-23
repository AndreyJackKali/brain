"use client"

import { Separator as SeparatorPrimitive } from "@base-ui/react/separator"
import { cn } from "cn"

const BASE_CLASS =
  "shrink-0 bg-border data-horizontal:h-px data-horizontal:w-full data-vertical:w-px data-vertical:self-stretch"

function Separator({
  className,
  orientation = "horizontal",
  ...props
}: SeparatorPrimitive.Props) {
  return (
    <SeparatorPrimitive
      data-slot="separator"
      orientation={orientation}
      className={
        typeof className === "function"
          ? (state) => cn(BASE_CLASS, className(state))
          : cn(BASE_CLASS, className)
      }
      {...props}
    />
  )
}

export { Separator }
