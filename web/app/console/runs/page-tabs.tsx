"use client";

import type { UseQueryResult } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import type { ReactNode } from "react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { cn } from "@/lib/utils";

export type PageTab = { id: string; label: string; content: ReactNode };

/**
 * The tabs under a page's top blocks, on the Runs page and the stage pages: the open one is `?tab=` (kept on reload,
 * linkable), the first by default; the runs query's last refresh on the right. The page reads `useSearchParams`: its
 * route wraps it in a Suspense boundary.
 */
export function PageTabs({ tabs, runs }: { tabs: readonly PageTab[]; runs: Pick<UseQueryResult, "isFetching" | "dataUpdatedAt"> }) {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const requested = params.get("tab");
  const tab = tabs.find((t) => t.id === requested)?.id ?? tabs[0].id;

  const select = (value: string) => {
    const next = new URLSearchParams(params);
    if (value === tabs[0].id) next.delete("tab");
    else next.set("tab", value);
    const query = next.toString();
    router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
  };

  return (
    <Tabs value={tab} onValueChange={select} className="gap-4">
      <div className="flex items-center gap-3 border-b">
        <TabsList variant="line" className="-mb-px h-9">
          {tabs.map((t) => (
            <TabsTrigger key={t.id} value={t.id} className="px-3">
              {t.label}
            </TabsTrigger>
          ))}
        </TabsList>
        <span className="ml-auto inline-flex items-center gap-1 text-xs text-muted-foreground">
          <RefreshCw className={cn("size-3", runs.isFetching && "animate-spin")} aria-hidden />
          {runs.dataUpdatedAt ? new Date(runs.dataUpdatedAt).toLocaleTimeString() : "loading"}
        </span>
      </div>
      {tabs.map((t) => (
        <TabsContent key={t.id} value={t.id}>
          {t.content}
        </TabsContent>
      ))}
    </Tabs>
  );
}
