import { mergeProps } from "@base-ui/react/merge-props"
import { useRender } from "@base-ui/react/use-render"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "cn"

const badgeVariants = cva(
  "group/badge inline-flex h-5 w-fit shrink-0 items-center justify-center gap-1 overflow-hidden rounded-none border font-mono uppercase tracking-widest border-transparent px-2 py-0.5 text-xs font-medium whitespace-nowrap transition-all focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50 has-data-[icon=inline-end]:pr-1.5 has-data-[icon=inline-start]:pl-1.5 aria-invalid:border-destructive aria-invalid:ring-destructive/20 dark:aria-invalid:ring-destructive/40 [&>svg]:pointer-events-none [&>svg]:size-3!",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-foreground [a]:hover:bg-primary/80",
        secondary:
          "bg-secondary text-secondary-foreground [a]:hover:bg-secondary/80",
        destructive:
          "bg-destructive/10 text-destructive focus-visible:ring-destructive/20 dark:bg-destructive/20 dark:focus-visible:ring-destructive/40 [a]:hover:bg-destructive/20",
        outline:
          "border-neon-cyan/40 bg-neon-cyan/5 text-neon-cyan [a]:hover:bg-muted [a]:hover:text-muted-foreground",
        ghost:
          "hover:bg-muted hover:text-muted-foreground dark:hover:bg-muted/50",
        link: "text-primary underline-offset-4 hover:underline",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
)

type BadgeVariant = NonNullable<VariantProps<typeof badgeVariants>["variant"]>

type BadgeState = {
  slot: "badge"
  variant: BadgeVariant
}

type BadgeProps = Omit<useRender.ComponentProps<"span">, "className"> &
  VariantProps<typeof badgeVariants> & {
    className?: string | ((state: BadgeState) => string | undefined)
  }

const VALID_VARIANTS = new Set<string>([
  "default",
  "secondary",
  "destructive",
  "outline",
  "ghost",
  "link",
])

function Badge({
  className,
  variant = "default",
  render,
  ...props
}: BadgeProps) {
  const resolvedVariant: BadgeVariant =
    typeof variant === "string" && VALID_VARIANTS.has(variant)
      ? (variant as BadgeVariant)
      : "default"
  const baseClassName = badgeVariants({ variant: resolvedVariant })
  const badgeState: BadgeState = {
    slot: "badge",
    variant: resolvedVariant,
  }
  const resolvedClassName =
    typeof className === "function"
      ? cn(baseClassName, className(badgeState))
      : cn(baseClassName, className)
  const safeProps = { ...props } as Record<string, unknown>
  delete safeProps["data-slot"]
  delete safeProps["data-variant"]

  return useRender({
    defaultTagName: "span",
    props: mergeProps<"span">(
      {
        className: resolvedClassName,
      },
      safeProps as useRender.ComponentProps<"span">
    ),
    render,
    state: badgeState,
  })
}

export { Badge, badgeVariants }
