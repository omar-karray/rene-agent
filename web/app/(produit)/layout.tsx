import type { ReactNode } from "react";
import Link from "next/link";
import { LocaleSwitch, LocaleSync } from "@/components/locale";
import { Providers } from "@/components/providers";
import { ModelBadge } from "./_components/model-badge";
import { ConsoleLink, ProductNav } from "./_components/nav";

/**
 * The product shell, French by default with an FR | EN switch (lib/i18n): header with the name, the screens, the model
 * badge and the switch.
 * The route group keeps the developer console (/console, English) on its own layout.
 */
export default function ProductLayout({ children }: { children: ReactNode }) {
  return (
    <Providers>
      <LocaleSync />
      <div className="product-shell flex min-h-full flex-1 flex-col bg-muted/30">
        <header className="sticky top-0 z-10 border-b bg-background/95 backdrop-blur">
          <div className="mx-auto flex w-full max-w-7xl flex-wrap items-center gap-x-4 gap-y-2 px-6 py-3">
            <Link href="/" className="text-base font-semibold tracking-tight">
              PO Copilot
            </Link>
            <div className="order-last w-full md:order-none md:w-auto md:flex-1">
              <ProductNav />
            </div>
            <div className="ml-auto flex items-center gap-2">
              <ModelBadge />
              <LocaleSwitch />
            </div>
          </div>
        </header>
        <main className="mx-auto w-full max-w-7xl flex-1 px-6 py-8">{children}</main>
        <footer className="mx-auto w-full max-w-7xl px-6 pb-6 text-xs text-muted-foreground">
          <ConsoleLink />
        </footer>
      </div>
    </Providers>
  );
}
