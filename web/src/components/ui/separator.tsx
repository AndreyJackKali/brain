"use client"

import { cloneElement, isValidElement } from "react"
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
  return typeof orientation === "string" && orientation.trim().toLowerCase() === "vertical"
    ? "vertical"
    : "horizontal"
}

function stripDecorativeAria(rawProps: Record<string, unknown>): Record<string, unknown> {
  const clean = { ...rawProps }
  delete clean["aria-orientation"]
  delete clean["aria-label"]
  delete clean["aria-labelledby"]
  return clean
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

  if (Boolean(decorative)) {
    const safeOuterProps = stripDecorativeAria(props as Record<string, unknown>)
    const decorativeRender: SeparatorPrimitive.Props["render"] =
      typeof render === "function"
        ? (renderProps, state) =>
            render(
              stripDecorativeAria(renderProps as Record<string, unknown>) as Parameters<
                typeof render
              >[0],
              state
            )
        : isValidElement<Record<string, unknown>>(render)
          ? (renderProps) => {
              const elemProps = stripDecorativeAria(
                (render.props ?? {}) as Record<string, unknown>
              )
              const domProps = stripDecorativeAria(renderProps as Record<string, unknown>)
              const mergedClass = cn(
                typeof domProps.className === "string" ? domProps.className : undefined,
                typeof elemProps.className === "string" ? elemProps.className : undefined
              )
              return cloneElement(render, {
                ...elemProps,
                ...domProps,
                "aria-orientation": undefined,
                "aria-label": undefined,
                "aria-labelledby": undefined,
                ...(mergedClass ? { className: mergedClass } : {}),
              })
            }
          : (renderProps) => {
              const safeDomProps = stripDecorativeAria(renderProps as Record<string, unknown>)
              return <div {...(safeDomProps as React.ComponentProps<"div">)} />
            }

    return (
      <SeparatorPrimitive
        {...(safeOuterProps as SeparatorPrimitive.Props)}
        data-slot="separator"
        orientation={resolvedOrientation}
        className={resolvedClassName}
        role="none"
        render={decorativeRender}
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
