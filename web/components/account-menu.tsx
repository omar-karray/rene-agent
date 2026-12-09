"use client";

import { LogIn, LogOut, Settings, UserRound } from "lucide-react";
import { HEADER_CONTROL } from "@/components/header-control";
import { useLocale } from "@/components/locale";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { DICTIONARIES, type Locale } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";

/**
 * The account's place in both top bars (the product and the console): an avatar opening a menu with the account's
 * settings, sign in and sign out. Not wired yet: there are no accounts until production puts the app behind its
 * sign-in, so every item is shown disabled, marked « Bientôt disponible ». Worded in the product's locale, or in
 * `locale` when given (the console is English only, ADR-025).
 */
export function AccountMenu({ className, locale }: { className?: string; locale?: Locale }) {
  const productLocale = useLocale();
  const a = DICTIONARIES[locale ?? productLocale].shell.account;
  return (
    <DropdownMenu>
      <DropdownMenuTrigger aria-label={a.open} title={a.open} className={cn(HEADER_CONTROL, "w-8 px-0", className)}>
        <span className="flex size-6 items-center justify-center rounded-full border bg-muted text-muted-foreground">
          <UserRound className="size-3.5" aria-hidden />
        </span>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="min-w-52">
        <DropdownMenuLabel className="flex flex-col gap-0.5">
          <span>{a.signedOut}</span>
          <span className="text-xs font-normal text-muted-foreground">{a.soon}</span>
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem disabled>
          <Settings aria-hidden />
          {a.settings}
        </DropdownMenuItem>
        <DropdownMenuItem disabled>
          <LogIn aria-hidden />
          {a.signIn}
        </DropdownMenuItem>
        <DropdownMenuItem disabled>
          <LogOut aria-hidden />
          {a.signOut}
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
