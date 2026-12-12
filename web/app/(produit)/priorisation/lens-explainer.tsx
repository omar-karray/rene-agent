"use client";

import { useQuery } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatNumber, type Locale } from "@/lib/i18n/locale";
import { SEGMENTS } from "@/lib/product";
import { strategyApi, type Lens, type Strategy } from "@/lib/strategy";
import { cn } from "@/lib/utils";
import { Num } from "../_components/text";

/** The canon's lenses (`GET /strategy`): read once per session, they only change with `strategy.yaml`. */
export function useStrategy() {
  return useQuery({ queryKey: ["strategy"], queryFn: strategyApi.get, staleTime: Infinity });
}

/**
 * What the selected lens changes (TT.5, explain-only): its segment weights in Reach, nothing else, and the key
 * results it serves, as the canon states them. Shown in the toolbar's « ? » under the settings' sentences (rev 2).
 * Every number is the API's; names and KR texts stay French.
 */
export function LensExplainer({
  lens,
  strategy,
  locale,
  t,
}: {
  lens: Lens;
  strategy: Strategy;
  locale: Locale;
  t: Dictionary;
}) {
  const s = t.strategy;
  return (
    <section aria-labelledby="lens-explainer" className="flex flex-col gap-3 border-t pt-3 text-sm">
      <div className="flex flex-col gap-1">
        <h2 id="lens-explainer" className="font-medium">
          {s.title(lens.name)}
        </h2>
        <p className="text-muted-foreground">{s.rule}</p>
      </div>
      <div className="flex flex-col gap-3">
        <div className="flex flex-col gap-1.5">
          <h3 className="text-xs font-medium text-muted-foreground">{s.weights}</h3>
          <ul className="flex flex-wrap gap-2">
            {SEGMENTS.map((segment) => {
              const weight = lens.segment_weights[segment];
              return (
                <li
                  key={segment}
                  className={cn(
                    "flex items-baseline gap-1.5 rounded-md border px-2 py-1",
                    weight > 1 ? "border-foreground/40" : "text-muted-foreground",
                  )}
                >
                  <span>{t.common.segments[segment]}</span>
                  <Num className={cn(weight > 1 && "font-medium text-foreground")}>
                    {s.weight(formatNumber(weight, locale))}
                  </Num>
                </li>
              );
            })}
          </ul>
        </div>
        <div className="flex flex-col gap-1.5">
          <h3 className="text-xs font-medium text-muted-foreground">{s.serves}</h3>
          <ul className="flex flex-col gap-1.5">
            {lens.okrs.map((okr) => (
              <li key={okr.id} lang="fr">
                <span className="font-medium">
                  <Num>{okr.id}</Num> · {okr.objective}
                </span>
                <ul className="mt-0.5 flex flex-col gap-0.5 text-muted-foreground">
                  {okr.key_results.map((kr) => (
                    <li key={kr.id}>
                      <Num className="text-foreground">{kr.id}</Num> {kr.text}
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ul>
          <a
            href={strategy.wiki_url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex w-fit items-center gap-1 text-xs text-muted-foreground underline-offset-2 hover:text-foreground hover:underline"
          >
            {s.wikiPage}
            <ExternalLink className="size-3" aria-hidden />
          </a>
        </div>
      </div>
    </section>
  );
}
