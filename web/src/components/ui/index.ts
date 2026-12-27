import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "./accordion"
import { Badge, badgeVariants } from "./badge"
import { Button, buttonVariants } from "./button"
import { ScrollArea, ScrollBar } from "./scroll-area"
import { Separator, type SeparatorProps } from "./separator"
import { Skeleton } from "./skeleton"
import { Tabs, TabsContent, TabsList, TabsTrigger, tabsListVariants } from "./tabs"
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "./tooltip"

const UI_DATA_SLOTS = Object.freeze([
  "accordion",
  "accordion-item",
  "accordion-header",
  "accordion-trigger",
  "accordion-trigger-icon",
  "accordion-content",
  "badge",
  "button",
  "scroll-area",
  "scroll-area-viewport",
  "scroll-area-scrollbar",
  "scroll-area-thumb",
  "scroll-area-corner",
  "separator",
  "skeleton",
  "tabs",
  "tabs-list",
  "tabs-trigger",
  "tabs-content",
  "tooltip-provider",
  "tooltip",
  "tooltip-trigger",
  "tooltip-content",
  "tooltip-arrow",
] as const)

type UiDataSlot = (typeof UI_DATA_SLOTS)[number]

const SLOT_LOOKUP: Record<string, UiDataSlot> = Object.assign(
  Object.create(null) as Record<string, UiDataSlot>,
  Object.fromEntries(UI_DATA_SLOTS.map((slot) => [slot, slot]))
)

function hasUnsafeControlOrFormatChar(value: string): boolean {
  for (let i = 0; i < value.length; i += 1) {
    const code = value.charCodeAt(i)
    if (
      code <= 0x1f ||
      (code >= 0x7f && code <= 0x9f) ||
      (code >= 0x200b && code <= 0x200f) ||
      (code >= 0x202a && code <= 0x202e) ||
      (code >= 0x2060 && code <= 0x2069) ||
      code === 0xfeff ||
      (code >= 0xd800 && code <= 0xdfff)
    ) {
      return true
    }
  }
  return false
}

function normalizeUiDataSlot(raw: unknown): UiDataSlot | null {
  if (typeof raw !== "string" || hasUnsafeControlOrFormatChar(raw)) return null
  const normalized = raw.trim().toLowerCase()
  if (!normalized || !Object.hasOwn(SLOT_LOOKUP, normalized)) return null
  return SLOT_LOOKUP[normalized]
}

export {
  Accordion,
  AccordionItem,
  AccordionTrigger,
  AccordionContent,
  Badge,
  badgeVariants,
  Button,
  buttonVariants,
  ScrollArea,
  ScrollBar,
  Separator,
  Skeleton,
  Tabs,
  TabsList,
  TabsTrigger,
  TabsContent,
  tabsListVariants,
  Tooltip,
  TooltipTrigger,
  TooltipContent,
  TooltipProvider,
  UI_DATA_SLOTS,
  normalizeUiDataSlot,
}
export type { SeparatorProps, UiDataSlot }
