"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Activity, LogOut, Settings, UserRound } from "lucide-react";
import { panelStore, setPanelPrefs } from "@/components/activity-panel/store";
import { HEADER_CONTROL } from "@/components/header-control";
import { useLocale } from "@/components/locale";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuSwitchItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { initials, isAdmin, roleOf, signOutKind, type Account } from "@/lib/account";
import { PANEL_WORDS } from "@/lib/activity-panel";
import { api } from "@/lib/api";
import { SIGNED_OUT_HREF, signOut } from "@/lib/auth";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES, type Locale } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";

type Words = Dictionary["shell"]["account"];

/**
 * The account's place in both top bars (the product and the console): an avatar opening a menu with the signed-in
 * person, a link to the settings screen and the sign-out. René's sign-in (ADR-122) names the person (`GET /api/me`):
 * the avatar shows their initials, the menu their name, e-mail and role, and « Se déconnecter » ends the session
 * (`POST /api/auth/sign-out`, lib/auth) then opens René's sign-in in its signed-out view. Without the sign-in
 * (`AUTH_GATE=off`, the loopback entry): « Session locale », and « Se déconnecter » only opens that view (there is no
 * session to end). Worded in the product's locale, or in `locale` when given (the console is English only, ADR-025).
 * An admin also gets « Activity panel », the developer's activity window turned on or off for this browser (English
 * in both locales: a developer tool, like the console).
 */
export function AccountMenu({
  settingsHref,
  className,
  locale,
}: {
  settingsHref: string;
  className?: string;
  locale?: Locale;
}) {
  const productLocale = useLocale();
  const a = DICTIONARIES[locale ?? productLocale].shell.account;
  // who is signed in does not change while the page is open: one fetch per visit
  const me = useQuery({ queryKey: ["me"], queryFn: api.me, staleTime: Infinity });
  const account = me.data;
  const person = account?.gated ? account : null;
  const label = person ? a.openAs(person.name ?? person.username) : a.open;
  const leaving = signOutKind(account);
  return (
    <DropdownMenu>
      <DropdownMenuTrigger aria-label={label} title={label} className={cn(HEADER_CONTROL, "w-8 px-0", className)}>
        <span className="flex size-6 items-center justify-center rounded-full border bg-muted text-[10px] font-medium text-muted-foreground">
          {person ? initials(person) : <UserRound className="size-3.5" aria-hidden />}
        </span>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="min-w-56">
        <DropdownMenuLabel className="flex flex-col gap-0.5">
          <Identity account={account} failed={me.isError} a={a} />
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem asChild>
          <Link href={settingsHref}>
            <Settings aria-hidden />
            {a.settings}
          </Link>
        </DropdownMenuItem>
        {leaving === "end" && (
          // the API ends the session, then a full page load: nothing of the person stays in the page
          <DropdownMenuItem onSelect={() => void signOut(fetch, (href) => window.location.assign(href))}>
            <LogOut aria-hidden />
            {a.signOut}
          </DropdownMenuItem>
        )}
        {leaving === "show" && (
          <DropdownMenuItem asChild>
            {/* the local session: René's sign-in in its signed-out view (there is no session to end) */}
            <Link href={SIGNED_OUT_HREF}>
              <LogOut aria-hidden />
              {a.signOut}
            </Link>
          </DropdownMenuItem>
        )}
        {account && isAdmin(account) && (
          <>
            {/* a developer tool, last: out of the way of the person's own items */}
            <DropdownMenuSeparator />
            <ActivityPanelToggle />
          </>
        )}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

/** « Activity panel »: on opens the window (bottom right), off takes it away; remembered per browser. */
function ActivityPanelToggle() {
  const on = panelStore.useLayout().enabled;
  return (
    <DropdownMenuSwitchItem
      lang="en"
      checked={on}
      onCheckedChange={(checked) => setPanelPrefs(checked ? { enabled: true, mode: "open" } : { enabled: false })}
      title={PANEL_WORDS.toggleHint}
    >
      <Activity aria-hidden />
      {PANEL_WORDS.toggle}
    </DropdownMenuSwitchItem>
  );
}

/** The menu's heading: the person (name, e-mail, role), the local session, or why there is neither. */
function Identity({ account, failed, a }: { account: Account | undefined; failed: boolean; a: Words }) {
  const muted = "text-xs font-normal text-muted-foreground";
  if (!account) {
    return failed ? <span>{a.unavailable}</span> : <span aria-hidden className="h-4 w-28 animate-pulse rounded bg-muted" />;
  }
  if (!account.gated) {
    return (
      <>
        <span>{a.local}</span>
        <span className={muted}>{a.localHint}</span>
      </>
    );
  }
  return (
    <>
      <span className="truncate">{account.name ?? account.username}</span>
      {account.email && <span className={cn(muted, "truncate")}>{account.email}</span>}
      <span className={muted}>{a.roles[roleOf(account.groups)]}</span>
    </>
  );
}
