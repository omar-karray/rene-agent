"use client";

import { useQuery } from "@tanstack/react-query";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { api, type DataView } from "../_lib/api";
import { AiBlock, AiLabel, AiText } from "../_components/ai";
import { QueryError } from "../_components/status";

function Tile({ label, value, hint }: { label: string; value: number; hint?: string }) {
  return (
    <div className="rounded-lg border bg-background px-4 py-3">
      <div className="text-2xl font-semibold tabular-nums">{value}</div>
      <div className="text-xs text-muted-foreground">{label}</div>
      {hint && <div className="mt-1 text-[11px] text-muted-foreground">{hint}</div>}
    </div>
  );
}

function Breakdown({ title, counts }: { title: string; counts: Record<string, number> }) {
  const rows = Object.entries(counts).sort(([, a], [, b]) => b - a);
  return (
    <div className="text-xs">
      <div className="mb-1 font-medium">{title}</div>
      <div className="flex flex-wrap gap-1.5">
        {rows.length === 0 && <span className="text-muted-foreground">nothing yet</span>}
        {rows.map(([key, n]) => (
          <Badge key={key} variant="secondary" className="font-mono text-[11px]">
            {key} {n}
          </Badge>
        ))}
      </div>
    </div>
  );
}

/** The themes René produced: grouped by code (the size is a count), named and summed up by the model (violet). */
function Themes({ data }: { data: DataView }) {
  return (
    <Card size="sm">
      <CardHeader>
        <CardTitle className="flex flex-wrap items-center gap-2">
          Themes
          <AiLabel>named by the model</AiLabel>
        </CardTitle>
        <CardDescription>
          Grouped by code, named and summarised by the model (in French, like the feedback). Size: feedback linked to
          the theme, counted by Postgres.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {data.themes.length === 0 ? (
          <p className="text-sm text-muted-foreground">No theme yet: run Analyze above.</p>
        ) : (
          <table className="w-full text-sm">
            <thead className="text-left text-xs text-muted-foreground">
              <tr>
                <th className="w-12 pb-2 font-medium">size</th>
                <th className="pb-2 font-medium">label</th>
                <th className="hidden pb-2 font-medium lg:table-cell">summary</th>
              </tr>
            </thead>
            <tbody>
              {data.themes.map((t) => (
                <tr key={t.id} className="border-t align-top">
                  <td className="py-2 font-mono tabular-nums">{t.size}</td>
                  <td className="py-2 pr-4 font-medium">
                    <AiText>{t.label}</AiText>
                  </td>
                  <td className="hidden py-2 lg:table-cell">
                    <AiBlock className="text-muted-foreground">
                      <span lang="fr">{t.summary}</span>
                    </AiBlock>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </CardContent>
    </Card>
  );
}

/** What the pipeline has produced so far: counts by code, then the themes René named. Refreshed every 10 s. */
export function DataTab() {
  const data = useQuery({ queryKey: ["data"], queryFn: api.data, refetchInterval: 10_000 });
  if (data.error) return <QueryError error={data.error} />;
  if (!data.data) return <Skeleton className="h-48" />;
  const d = data.data;
  return (
    <section className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-5">
        <Tile label="feedback" value={d.feedback} hint="collected by ingest" />
        <Tile label="read by the model" value={d.processed} hint="analyze: read_feedback" />
        <Tile label="embedded" value={d.embedded} hint="analyze: embed_feedback (in-process)" />
        <Tile label="in a theme" value={d.in_themes} hint={`${d.themes.length} themes`} />
        <Tile label="flagged" value={d.flagged} hint="text addressed to an AI" />
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        <Breakdown title="By channel" counts={d.by_channel} />
        <Breakdown title="By kind, as the model read them" counts={d.by_kind} />
      </div>
      <Themes data={d} />
    </section>
  );
}
