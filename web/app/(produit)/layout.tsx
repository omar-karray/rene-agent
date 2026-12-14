import type { ReactNode } from "react";
import { AccountMenu } from "@/components/account-menu";
import { LocaleMenu, LocaleSync } from "@/components/locale";
import { Providers } from "@/components/providers";
import { ThemeMenu } from "@/components/theme-menu";
import { ChatDockSpace, ChatProvider } from "./_components/chat/chat-context";
import { ChatWindow } from "./_components/chat/chat-window";
import { ActivityPanel } from "./_components/activity/activity-window";
import { LiveChangesStream } from "./_components/live/live-stream";
import { LiveWorkStream } from "./_components/live/live-work";
import { FeedbackSheetProvider } from "./_components/feedback-sheet";
import { Credit } from "./_components/credit";
import { DocsLink, ProductNav, ScreensMenu, SettingsLink } from "./_components/nav";
import { SYSTEM } from "./_lib/screens";
import { Wordmark } from "./_components/wordmark";

/**
 * The product shell, French by default (lib/i18n), light, dark or as the system says (lib/theme.ts). The top bar: the
 * wordmark, the chain's screens (a menu below 1024 px), then the settings gear (the chat's model and the system's
 * state), the language menu, the theme menu and the account's avatar (the signed-in person, the sign-out). One fixed
 * height (h-14), sticky, translucent with a blur over what scrolls under it, a hairline below.
 * René's window (⌘K: a pill bottom left, then docked on the left or floating) and the feedback sheet (right) live
 * here, above the pages: a turn keeps streaming while the PO changes page, and every screen opens « #123 » in the
 * same sheet, which never closes the window.
 * The footer carries the credit line. The route group keeps the developer console (/console, English) on its own
 * layout.
 */
export default function ProductLayout({ children }: { children: ReactNode }) {
  return (
    <Providers>
      <LocaleSync />
      {/* Every change the PO makes, wherever they make it, into the live memory: the screens play it as it lands. */}
      <LiveChangesStream />
      {/* What each run does to each object, as it does it (R7): the screens show the assistant at work on it. */}
      <LiveWorkStream />
      <ChatProvider>
        <FeedbackSheetProvider>
          <div className="product-shell flex min-h-full flex-1 flex-col bg-canvas">
            <header
              data-product-header
              className="sticky top-0 z-30 border-b bg-background/85 backdrop-blur-md backdrop-saturate-150 supports-[backdrop-filter]:bg-background/70"
            >
              <div className="mx-auto flex h-14 w-full max-w-7xl items-center gap-4 px-6 lg:gap-7">
                <Wordmark />
                <ProductNav className="hidden min-w-0 lg:flex" />
                <div className="ml-auto flex shrink-0 items-center gap-0.5">
                  <DocsLink />
                  <SettingsLink />
                  <span aria-hidden className="mx-1.5 h-4 w-px bg-border" />
                  <LocaleMenu />
                  <ThemeMenu />
                  <AccountMenu settingsHref={SYSTEM.reglages.href} className="ml-1" />
                  <ScreensMenu className="ml-1 lg:hidden" />
                </div>
              </div>
            </header>
            {/* Docked, René's panel holds the left edge below the top bar: the page moves right beside it. */}
            <ChatDockSpace>
              <main className="mx-auto w-full min-w-0 max-w-7xl flex-1 px-6 py-8">{children}</main>
              {/* Its bottom padding clears the assistant's launcher, bottom left. */}
              <footer className="mx-auto w-full max-w-7xl px-6 pb-20 text-center text-xs text-muted-foreground">
                <Credit />
              </footer>
            </ChatDockSpace>
          </div>
          <ChatWindow />
          {/* The developer's activity window: an admin's, off until turned on from the account menu. */}
          <ActivityPanel />
        </FeedbackSheetProvider>
      </ChatProvider>
    </Providers>
  );
}
