"use client"

import { Accordion as AccordionPrimitive } from "@base-ui/react/accordion"
import { cn } from "cn"
import { ChevronDownIcon, ChevronUpIcon } from "lucide-react"

function mergeClassName<S>(
  base: string,
  className: string | ((state: S) => string | undefined) | undefined
): string | ((state: S) => string) {
  return typeof className === "function"
    ? (state) => cn(base, className(state))
    : cn(base, className)
}

function resolveOrientation(
  orientation: AccordionPrimitive.Root.Props["orientation"]
): "horizontal" | "vertical" {
  return typeof orientation === "string" && orientation.trim().toLowerCase() === "horizontal"
    ? "horizontal"
    : "vertical"
}

function sanitizeValueList<T>(raw: readonly T[] | undefined): T[] | undefined {
  if (raw === undefined) return undefined
  if (!Array.isArray(raw)) return []
  const out: T[] = []
  const seen = new Set<unknown>()
  for (const entry of raw) {
    if (entry === null || entry === undefined || Number.isNaN(entry)) continue
    if (seen.has(entry)) continue
    seen.add(entry)
    out.push(entry)
  }
  return out
}

function Accordion({
  className,
  orientation = "vertical",
  defaultValue,
  value,
  ...props
}: AccordionPrimitive.Root.Props) {
  const sanitizedDefault = sanitizeValueList(defaultValue)
  const sanitizedValue = sanitizeValueList(value)
  return (
    <AccordionPrimitive.Root
      {...props}
      {...(sanitizedDefault !== undefined ? { defaultValue: sanitizedDefault } : {})}
      {...(sanitizedValue !== undefined ? { value: sanitizedValue } : {})}
      data-slot="accordion"
      orientation={resolveOrientation(orientation)}
      className={mergeClassName("flex w-full flex-col", className)}
    />
  )
}

function AccordionItem({ className, ...props }: AccordionPrimitive.Item.Props) {
  return (
    <AccordionPrimitive.Item
      {...props}
      data-slot="accordion-item"
      className={mergeClassName("not-last:border-b", className)}
    />
  )
}

function AccordionTrigger({
  className,
  children,
  ...props
}: AccordionPrimitive.Trigger.Props) {
  const safeTriggerProps = { ...(props as Record<string, unknown>) }
  if ("type" in safeTriggerProps) {
    const rawType = typeof safeTriggerProps.type === "string" ? safeTriggerProps.type.trim().toLowerCase() : ""
    safeTriggerProps.type =
      rawType === "button" || rawType === "submit" || rawType === "reset" ? rawType : "button"
  }

  return (
    <AccordionPrimitive.Header data-slot="accordion-header" className="flex">
      <AccordionPrimitive.Trigger
        {...(safeTriggerProps as AccordionPrimitive.Trigger.Props)}
        data-slot="accordion-trigger"
        className={mergeClassName(
          "group/accordion-trigger relative flex flex-1 items-start justify-between rounded-lg border border-transparent py-2.5 text-left text-sm font-medium transition-all outline-none hover:underline focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:after:border-ring disabled:pointer-events-none disabled:opacity-50 data-disabled:pointer-events-none data-disabled:opacity-50 aria-disabled:pointer-events-none aria-disabled:opacity-50 **:data-[slot=accordion-trigger-icon]:ml-auto **:data-[slot=accordion-trigger-icon]:size-4 **:data-[slot=accordion-trigger-icon]:text-muted-foreground",
          className
        )}
      >
        {children}
        <ChevronDownIcon
          data-slot="accordion-trigger-icon"
          aria-hidden="true"
          focusable="false"
          className="pointer-events-none shrink-0 group-aria-expanded/accordion-trigger:hidden"
        />
        <ChevronUpIcon
          data-slot="accordion-trigger-icon"
          aria-hidden="true"
          focusable="false"
          className="pointer-events-none hidden shrink-0 group-aria-expanded/accordion-trigger:inline"
        />
      </AccordionPrimitive.Trigger>
    </AccordionPrimitive.Header>
  )
}

function AccordionContent({
  className,
  children,
  ...props
}: AccordionPrimitive.Panel.Props) {
  return (
    <AccordionPrimitive.Panel
      {...props}
      data-slot="accordion-content"
      className={
        typeof className === "function"
          ? (state) =>
              cn(
                "overflow-hidden text-sm data-open:animate-accordion-down data-closed:animate-accordion-up",
                className(state)
              )
          : "overflow-hidden text-sm data-open:animate-accordion-down data-closed:animate-accordion-up"
      }
    >
      <div
        className={cn(
          "h-(--accordion-panel-height) pt-0 pb-2.5 data-ending-style:h-0 data-starting-style:h-0 [&_a]:underline [&_a]:underline-offset-3 [&_a]:hover:text-foreground [&_p:not(:last-child)]:mb-4",
          typeof className === "string" ? className : undefined
        )}
      >
        {children}
      </div>
    </AccordionPrimitive.Panel>
  )
}

export { Accordion, AccordionItem, AccordionTrigger, AccordionContent }
