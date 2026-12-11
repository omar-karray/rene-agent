import type { Metadata } from "next";
import { ConsoleMark, ConsoleMenu, ConsoleNav, ReneAppLink } from "./_components/nav";
import { ReadOnlyChip } from "./_components/can-act";
import { Providers } from "@/components/providers";
import { AccountMenu } from "@/components/account-menu";
import { ThemeMenu } from "@/components/theme-menu";
import { pageTitle } from "@/lib/brand";

export const metadata: Metadata = {
  title: pageTitle("Console"),
  description: "Developer console: architecture, the pipeline stage by stage, the agent, generators and settings.",
};

/**
 * Developer console (owner's tool, in English, ADR-025; product screens stay in French, AGENTS.md rule 10). The top
 * bar is built like René's (h-14, sticky, translucent with a blur, a hairline below) with its own mark, the sections,
 * a link to René's app (a new tab), the theme menu and the account's avatar (the signed-in person, the sign-out), with
 * « Read-only » before it for a reviewer (ADR-107); no language menu. The query client wraps the top bar too: the
 * account menu fetches the person.
 */
export default function ConsoleLayout({ children }: LayoutProps<"/console">) {
  return (
    <Providers>
      <div lang="en" data-console className="flex min-h-full flex-1 flex-col bg-canvas">
        <header className="sticky top-0 z-30 border-b bg-background/85 backdrop-blur-md backdrop-saturate-150 supports-[backdrop-filter]:bg-background/70">
          <div className="mx-auto flex h-14 w-full max-w-7xl items-center gap-4 px-6 lg:gap-7">
            <ConsoleMark />
            <ConsoleNav className="hidden min-w-0 lg:flex" />
            <div className="ml-auto flex shrink-0 items-center gap-0.5">
              <ReneAppLink className="mr-1" />
              <ThemeMenu locale="en" />
              <ReadOnlyChip />
              <AccountMenu locale="en" settingsHref="/console/settings" className="ml-1" />
              <ConsoleMenu className="ml-1 lg:hidden" />
            </div>
          </div>
        </header>
        <main className="mx-auto w-full max-w-7xl flex-1 px-6 py-6">{children}</main>
      </div>
    </Providers>
  );
}
