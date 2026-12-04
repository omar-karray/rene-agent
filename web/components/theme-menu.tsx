"use client";

import { Monitor, Moon, Sun, type LucideIcon } from "lucide-react";
import { HEADER_CONTROL } from "@/components/header-control";
import { useLocale } from "@/components/locale";
import { setThemeChoice, useThemeChoice } from "@/components/theme";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { DICTIONARIES, type Locale } from "@/lib/i18n/locale";
import { parseTheme, THEMES, type ThemeChoice } from "@/lib/theme";
import { cn } from "@/lib/utils";

const ICON: Record<ThemeChoice, LucideIcon> = { light: Sun, dark: Moon, system: Monitor };

/**
 * Clair · Sombre · Système: an icon trigger showing the current choice, a radio list with a check on it. Worded in
 * the product's locale, or in `locale` when given (the developer console is English only, ADR-025).
 */
export function ThemeMenu({ className, locale }: { className?: string; locale?: Locale }) {
  const productLocale = useLocale();
  const t = DICTIONARIES[locale ?? productLocale];
  const choice = useThemeChoice();
  const Current = ICON[choice];
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        aria-label={t.shell.themeCurrent(t.shell.themes[choice])}
        title={t.shell.themeCurrent(t.shell.themes[choice])}
        className={cn(HEADER_CONTROL, "w-8 px-0", className)}
      >
        <Current className="size-4" aria-hidden />
      </DropdownMenuTrigger>
      <DropdownMenuContent className="min-w-40">
        <DropdownMenuLabel>{t.shell.theme}</DropdownMenuLabel>
        <DropdownMenuRadioGroup value={choice} onValueChange={(value) => setThemeChoice(parseTheme(value))}>
          {THEMES.map((theme) => {
            const Icon = ICON[theme];
            return (
              <DropdownMenuRadioItem key={theme} value={theme}>
                <Icon className="text-muted-foreground" aria-hidden />
                {t.shell.themes[theme]}
              </DropdownMenuRadioItem>
            );
          })}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
