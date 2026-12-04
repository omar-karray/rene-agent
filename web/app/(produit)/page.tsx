"use client";

import Link from "next/link";
import { useT } from "@/components/locale";
import { cn } from "@/lib/utils";
import { FeedbackSheetProvider } from "./_components/feedback-sheet";
import { SinceLastVisit } from "./_home/since-last-visit";
import { SCREENS } from "./_lib/screens";

const STEPS = ["comprendre", "arbitrer", "formaliser"] as const;

export default function Home() {
  const t = useT();
  return (
    <FeedbackSheetProvider>
      <div className="flex flex-col gap-10">
        <section className="flex max-w-3xl flex-col gap-3 pt-4">
          <h1 className="text-3xl font-semibold tracking-tight">{t.home.title}</h1>
          <p className="text-lg text-muted-foreground">{t.home.intro}</p>
        </section>

        <SinceLastVisit />

        <ol className="grid gap-3 sm:grid-cols-3">
          {STEPS.map((id, i) => (
            <li key={id} className="rounded-xl border bg-background p-4">
              <p className="text-xs font-medium text-muted-foreground">{t.home.step(i + 1)}</p>
              <p className="mt-1 font-medium">{t.home.steps[id].title}</p>
              <p className="mt-1 text-sm text-muted-foreground">{t.home.steps[id].text}</p>
            </li>
          ))}
        </ol>

        <section className="flex flex-col gap-3">
          <h2 className="text-sm font-medium text-muted-foreground">{t.home.screens}</h2>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {SCREENS.map((s) => (
              <Link
                key={s.href}
                href={s.href}
                className={cn(
                  "flex flex-col gap-1 rounded-xl border bg-background p-4 transition-colors hover:border-foreground/30",
                  !s.ready && "bg-background/60",
                )}
              >
                <span className="flex items-center justify-between gap-2 font-medium">
                  {t.screens[s.id].label}
                  {!s.ready && <span className="text-xs font-normal text-muted-foreground">{t.shell.soon}</span>}
                </span>
                <span className="text-sm text-muted-foreground">{t.screens[s.id].summary}</span>
              </Link>
            ))}
          </div>
        </section>
      </div>
    </FeedbackSheetProvider>
  );
}
