import type { ReactNode } from "react";
import Link from "next/link";
import { LocaleSwitch, LocaleSync } from "@/components/locale";
import { Providers } from "@/components/providers";
import { ChatProvider } from "./_components/chat/chat-context";
import { ChatLauncher } from "./_components/chat/chat-launcher";
import { ChatPanel } from "./_components/chat/chat-panel";
import { FeedbackSheetProvider } from "./_components/feedback-sheet";
import { ModelBadge } from "./_components/model-badge";
import { ConsoleLink, ProductNav } from "./_components/nav";

/**
 * The product shell, French by default with an FR | EN switch (lib/i18n): header with the name, the screens, the
 * assistant's launcher, the model badge and the switch.
 * The assistant panel and the feedback sheet live here, above the pages: a turn keeps streaming while the PO changes
 * page, and every screen opens « #123 » in the same sheet. A docked panel pushes the page by `--chat-offset`.
 * The route group keeps the developer console (/console, English) on its own layout.
 */
export default function ProductLayout({ children }: { children: ReactNode }) {
  return (
    <Providers>
      <LocaleSync />
      <ChatProvider>
        <FeedbackSheetProvider>
          <div className="product-shell flex min-h-full flex-1 flex-col bg-muted/30 pr-[var(--chat-offset,0px)] transition-[padding] duration-200">
            <header className="sticky top-0 z-10 border-b bg-background/95 backdrop-blur">
              <div className="mx-auto flex w-full max-w-7xl flex-wrap items-center gap-x-4 gap-y-2 px-6 py-3 md:flex-nowrap">
                <Link href="/" className="shrink-0 text-base font-semibold tracking-tight whitespace-nowrap">
                  PO Copilot
                </Link>
                <div className="order-last w-full md:order-none md:w-auto md:min-w-0 md:flex-1">
                  <ProductNav />
                </div>
                <div className="ml-auto flex shrink-0 items-center gap-2">
                  <ChatLauncher />
                  <ModelBadge />
                  <LocaleSwitch />
                </div>
              </div>
            </header>
            <main className="mx-auto w-full min-w-0 max-w-7xl flex-1 px-6 py-8">{children}</main>
            <footer className="mx-auto w-full max-w-7xl px-6 pb-6 text-xs text-muted-foreground">
              <ConsoleLink />
            </footer>
          </div>
          <ChatPanel />
        </FeedbackSheetProvider>
      </ChatProvider>
    </Providers>
  );
}
