"use client";

import { ChevronDown, type LucideIcon } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { cn } from "@/lib/utils";

/**
 * A card's answers (the owner's pick A, 2026-12-11): at most three controls, at the kit's XS size, no icons. One
 * primary (the inverted look: the person's « yes », the only high-contrast button), then secondary ones (a hairline),
 * then quiet ones (ghost), then, when there are more choices than fit, a menu button whose items each say what they do
 * (the model and skill menus' style: the title, a muted line under it).
 *
 * The caller decides which answers are visible and which go in the menu (`splitActions` is the plain rule); the row
 * only draws them. `disabled` holds every control at once (the agent still writing the card, an answer on its way).
 */
export type ActionTone = "primary" | "secondary" | "quiet";

export type CardAction = {
  id: string;
  label: string;
  tone?: ActionTone;
  onSelect: () => void;
};

export type MenuAction = {
  id: string;
  label: string;
  /** One line, two at most: what the choice does. */
  description: string;
  icon?: LucideIcon;
  /** A choice that removes something (« Supprimer »): its title and icon in the destructive red. */
  danger?: boolean;
  onSelect: () => void;
};

const VARIANT = { primary: "default", secondary: "outline", quiet: "ghost" } as const;

/** The plain rule: everything visible when it fits in `max`; else the first `max - 1`, the rest behind the menu. */
export function splitActions<T>(actions: readonly T[], max = 3): { visible: T[]; menu: T[] } {
  if (actions.length <= max) return { visible: [...actions], menu: [] };
  return { visible: actions.slice(0, max - 1), menu: actions.slice(max - 1) };
}

export function ActionRow({
  actions,
  menu,
  disabled = false,
  className,
}: {
  actions: readonly CardAction[];
  /** The menu button's label (« More choices », or « ··· » with `ariaLabel` saying it) and its items; none or no items: no menu. */
  menu?: { label: string; ariaLabel?: string; items: readonly MenuAction[] };
  disabled?: boolean;
  className?: string;
}) {
  return (
    <div data-slot="action-row" className={cn("flex flex-wrap items-center gap-2", className)}>
      {actions.map((a) => (
        <Button key={a.id} type="button" size="xs" variant={VARIANT[a.tone ?? "secondary"]} disabled={disabled} onClick={a.onSelect}>
          {a.label}
        </Button>
      ))}
      {menu && menu.items.length > 0 && (
        <ActionMenu label={menu.label} ariaLabel={menu.ariaLabel} items={menu.items} disabled={disabled} />
      )}
    </div>
  );
}

/** The menu button (outline XS with its chevron) and its described items: opens below, flips up when there is no room. */
export function ActionMenu({
  label,
  ariaLabel,
  items,
  disabled = false,
}: {
  label: string;
  ariaLabel?: string;
  items: readonly MenuAction[];
  disabled?: boolean;
}) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild disabled={disabled}>
        <Button type="button" size="xs" variant="outline" disabled={disabled} aria-label={ariaLabel}>
          {label}
          <ChevronDown aria-hidden data-icon="inline-end" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" side="bottom" className="w-72">
        {items.map((item) => (
          <MenuActionItem key={item.id} item={item} />
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

/** A menu choice that says what it does: its icon on the title's line, the title, the line under it. */
export function MenuActionItem({ item }: { item: MenuAction }) {
  const Icon = item.icon;
  return (
    <DropdownMenuItem
      className={cn("items-start", item.danger && "text-destructive focus:bg-destructive/10 focus:text-destructive [&_svg]:text-destructive")}
      onSelect={item.onSelect}
    >
      {Icon ? <Icon aria-hidden className="mt-0.5 size-4" /> : null}
      <span className="flex min-w-0 flex-col gap-0.5">
        <span className="font-medium">{item.label}</span>
        <span className="line-clamp-2 text-[11px] leading-snug text-muted-foreground">{item.description}</span>
      </span>
    </DropdownMenuItem>
  );
}
