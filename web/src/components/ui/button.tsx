import { cloneElement, isValidElement } from "react"
import { Button as ButtonPrimitive } from "@base-ui/react/button"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "cn"

const VALID_VARIANTS = {
  default: true,
  outline: true,
  secondary: true,
  ghost: true,
  destructive: true,
  link: true,
} as const

const VALID_SIZES = {
  default: true,
  xs: true,
  sm: true,
  lg: true,
  icon: true,
  "icon-xs": true,
  "icon-sm": true,
  "icon-lg": true,
} as const

const UNSAFE_HREF_CHARS =
  /[\u0000-\u001F\u007F-\u009F\u202A-\u202E\u2066-\u2069\uD800-\uDFFF\\]/
const ALLOWED_SCHEMES = new Set(["https:", "http:", "mailto:", "tel:"])

function sanitizeHref(raw: unknown): string | undefined {
  if (typeof raw !== "string") return undefined
  const trimmed = raw.trim()
  if (!trimmed || trimmed.length > 2048 || UNSAFE_HREF_CHARS.test(trimmed)) {
    return undefined
  }
  if (trimmed.startsWith("//")) {
    return undefined
  }
  if (trimmed.startsWith("/") || trimmed.startsWith("#") || trimmed.startsWith("?")) {
    return trimmed
  }
  const schemeMatch = /^([a-zA-Z][a-zA-Z0-9+.-]*:)/.exec(trimmed)
  if (schemeMatch) {
    const scheme = schemeMatch[1].toLowerCase()
    if (!ALLOWED_SCHEMES.has(scheme)) {
      return undefined
    }
    if (scheme === "http:" || scheme === "https:") {
      try {
        const parsed = new URL(trimmed)
        if (!parsed.hostname || parsed.username || parsed.password) {
          return undefined
        }
      } catch {
        return undefined
      }
    }
    return trimmed
  }
  return trimmed.includes(":") ? undefined : trimmed
}

const buttonVariants = cva(
  "group/button cut cut-sm inline-flex shrink-0 items-center justify-center rounded-none border border-transparent bg-clip-padding font-mono text-xs font-medium uppercase tracking-[0.15em] whitespace-nowrap transition-all outline-none select-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 active:not-aria-[haspopup]:translate-y-px disabled:pointer-events-none disabled:opacity-50 aria-disabled:pointer-events-none aria-disabled:opacity-50 aria-invalid:border-destructive aria-invalid:ring-3 aria-invalid:ring-destructive/20 dark:aria-invalid:border-destructive/50 dark:aria-invalid:ring-destructive/40 [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-foreground hover:bg-neon-cyan hover:shadow-[0_0_24px_var(--neon-cyan)]",
        outline:
          "border-neon-cyan/40 bg-neon-cyan/5 text-neon-cyan hover:bg-neon-cyan/15 hover:text-foreground aria-expanded:bg-muted aria-expanded:text-foreground",
        secondary:
          "bg-secondary text-secondary-foreground hover:bg-[color-mix(in_oklch,var(--secondary),var(--foreground)_5%)] aria-expanded:bg-secondary aria-expanded:text-secondary-foreground",
        ghost:
          "text-muted-foreground hover:bg-muted hover:text-foreground aria-expanded:bg-muted aria-expanded:text-foreground dark:hover:bg-muted/50",
        destructive:
          "bg-destructive/10 text-destructive hover:bg-destructive/20 focus-visible:border-destructive/40 focus-visible:ring-destructive/20 dark:bg-destructive/20 dark:hover:bg-destructive/30 dark:focus-visible:ring-destructive/40",
        link: "text-primary underline-offset-4 hover:underline",
      },
      size: {
        default:
          "h-8 gap-1.5 px-2.5 has-data-[icon=inline-end]:pr-2 has-data-[icon=inline-start]:pl-2",
        xs: "h-6 gap-1 rounded-[min(var(--radius-md),10px)] px-2 text-xs in-data-[slot=button-group]:rounded-lg has-data-[icon=inline-end]:pr-1.5 has-data-[icon=inline-start]:pl-1.5 [&_svg:not([class*='size-'])]:size-3",
        sm: "h-7 gap-1 rounded-[min(var(--radius-md),12px)] px-2.5 text-[0.8rem] in-data-[slot=button-group]:rounded-lg has-data-[icon=inline-end]:pr-1.5 has-data-[icon=inline-start]:pl-1.5 [&_svg:not([class*='size-'])]:size-3.5",
        lg: "h-11 gap-2 px-5 has-data-[icon=inline-end]:pr-2 has-data-[icon=inline-start]:pl-2",
        icon: "size-8",
        "icon-xs":
          "size-6 rounded-[min(var(--radius-md),10px)] in-data-[slot=button-group]:rounded-lg [&_svg:not([class*='size-'])]:size-3",
        "icon-sm":
          "size-7 rounded-[min(var(--radius-md),12px)] in-data-[slot=button-group]:rounded-lg",
        "icon-lg": "size-9",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
)

type RenderElementProps = {
  href?: unknown
  tabIndex?: number
  type?: string
  "aria-disabled"?: boolean | "true" | "false"
}

function Button({
  className,
  variant = "default",
  size = "default",
  nativeButton,
  render,
  disabled,
  ...props
}: ButtonPrimitive.Props & VariantProps<typeof buttonVariants>) {
  const safeVariant =
    typeof variant === "string" && Object.hasOwn(VALID_VARIANTS, variant)
      ? variant
      : "default"
  const safeSize =
    typeof size === "string" && Object.hasOwn(VALID_SIZES, size)
      ? size
      : "default"
  const baseClassName = buttonVariants({ variant: safeVariant, size: safeSize })
  const isButtonElement = isValidElement(render) && render.type === "button"
  // Rendered as a link (or any non-<button> tag), it is not a native button and must not claim to be one.
  const resolvedNativeButton = nativeButton ?? (!render || isButtonElement)

  const renderAriaDisabled =
    isValidElement<RenderElementProps>(render) &&
    (render.props["aria-disabled"] === true || render.props["aria-disabled"] === "true")
  const propAriaDisabled = props["aria-disabled"] === true || props["aria-disabled"] === "true"
  const effectivelyDisabled = Boolean(disabled) || propAriaDisabled || renderAriaDisabled

  let safeRender = render
  if (isValidElement<RenderElementProps>(render)) {
    if (!resolvedNativeButton) {
      const nextProps: Partial<RenderElementProps> = {}
      let changed = false
      if ("href" in render.props) {
        const cleanedHref = effectivelyDisabled ? undefined : sanitizeHref(render.props.href)
        if (cleanedHref !== render.props.href) {
          nextProps.href = cleanedHref
          changed = true
        }
      }
      if (effectivelyDisabled) {
        if (props.tabIndex === undefined && render.props.tabIndex === undefined) {
          nextProps.tabIndex = -1
          changed = true
        }
        if (props["aria-disabled"] === undefined && render.props["aria-disabled"] !== true) {
          nextProps["aria-disabled"] = true
          changed = true
        }
      }
      if (changed) {
        safeRender = cloneElement(render, nextProps)
      }
    } else if (isButtonElement && render.props.type === undefined && props.type === undefined) {
      safeRender = cloneElement(render, { type: "button" })
    }
  }

  return (
    <ButtonPrimitive
      {...props}
      data-slot="button"
      disabled={disabled}
      nativeButton={resolvedNativeButton}
      render={safeRender}
      className={
        typeof className === "function"
          ? (state) => cn(baseClassName, className(state))
          : cn(baseClassName, className)
      }
    />
  )
}

export { Button, buttonVariants }
