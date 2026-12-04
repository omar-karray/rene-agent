"use client";

import { useQuery } from "@tanstack/react-query";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import { api, type GraphView, type PromptSummary } from "../_lib/api";
import { QueryError } from "../_components/status";
import { CallLink, PromptSheet, Prose } from "./prompt-detail";

/** A group of the list: one per graph, in pipeline order, then the shared retry, then the eval baseline. */
type Group = { key: string; title: string; summary: string; prompts: PromptSummary[] };

const OUTSIDE: Record<"shared" | "eval", { title: string; summary: string }> = {
  shared: { title: "shared", summary: "Sent by the LLM client itself, in any node: the one retry of a structured call." },
  eval: { title: "eval", summary: "Not used by the product: the free-agent baseline that make eval-baseline measures." },
};

function groups(prompts: PromptSummary[], graphs: GraphView[] | undefined): Group[] {
  const byKey = new Map<string, Group>();
  for (const p of prompts) {
    const key = p.graph ?? p.scope;
    if (!byKey.has(key)) {
      const outside = p.scope === "graph" ? undefined : OUTSIDE[p.scope];
      byKey.set(key, {
        key,
        title: outside?.title ?? key,
        summary: outside?.summary ?? graphs?.find((g) => g.name === key)?.summary ?? "",
        prompts: [],
      });
    }
    byKey.get(key)?.prompts.push(p);
  }
  return [...byKey.values()];
}

function Calls({ prompt }: { prompt: PromptSummary }) {
  if (prompt.calls === null)
    return (
      <span className="text-muted-foreground" title="Runs outside the graphs, so outside the call log">
        —
      </span>
    );
  return <span className="tabular-nums">{prompt.calls.toLocaleString()}</span>;
}

function Row({ prompt, onOpen, selected }: { prompt: PromptSummary; onOpen: () => void; selected: boolean }) {
  return (
    <tr
      className={cn("cursor-pointer border-t align-top hover:bg-muted/50", selected && "bg-muted/60")}
      onClick={onOpen}
      aria-selected={selected}
    >
      <td className="px-3 py-2">
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            onOpen();
          }}
          className="text-left font-mono font-medium underline-offset-2 outline-none hover:underline focus-visible:ring-2 focus-visible:ring-ring"
        >
          {prompt.name}
        </button>
        <p className="mt-0.5 max-w-xl text-xs text-muted-foreground">
          <Prose text={prompt.note} />
        </p>
      </td>
      <td className="px-3 py-2 font-mono text-xs whitespace-nowrap">
        {prompt.version ? `v${prompt.version}` : <span className="text-warn">unversioned</span>}
      </td>
      <td className="px-3 py-2 font-mono text-xs">
        {prompt.nodes.length > 0 ? (
          prompt.nodes.join(", ")
        ) : (
          <span className="font-sans text-muted-foreground">{prompt.scope === "shared" ? "any node" : "—"}</span>
        )}
        {prompt.sent_as === "message" && <span className="block font-sans text-muted-foreground">as a message</span>}
      </td>
      <td className="px-3 py-2 font-mono text-xs">{prompt.schema_name ?? <span className="text-muted-foreground">—</span>}</td>
      <td className="px-3 py-2 text-right text-xs">
        <Calls prompt={prompt} />
      </td>
      <td className="px-3 py-2 text-xs">
        {prompt.last_call ? <CallLink call={prompt.last_call} /> : <span className="text-muted-foreground">never</span>}
      </td>
    </tr>
  );
}

/**
 * The prompts page (TC.8): every prompt file grouped by the graph that sends it, with its version, nodes, output schema
 * and use from the call log; `?name=` opens one in the side panel (linkable, from Runs and Graphs too). Read-only.
 */
export function PromptsPage() {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const open = params.get("name");
  const prompts = useQuery({ queryKey: ["prompts"], queryFn: api.prompts });
  const graphs = useQuery({ queryKey: ["graphs"], queryFn: api.graphs, staleTime: Infinity });

  const show = (name: string | null) => {
    const next = new URLSearchParams(params);
    if (name) next.set("name", name);
    else next.delete("name");
    const query = next.toString();
    router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
  };

  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <h1 className="text-xl font-semibold tracking-tight">Prompts</h1>
        <p className="text-sm text-muted-foreground">
          Every prompt file, the graph and nodes that send it, the schema its answer fills, and its use from the call log.
          Click one for its text, its customer-text slots and its last calls.
        </p>
        <p className="text-sm">
          Read-only: a prompt changes in git (<code className="font-mono text-xs">api/app/prompts/</code>), then{" "}
          <code className="font-mono text-xs">make eval</code> (rule 6).
        </p>
      </div>

      {prompts.error ? (
        <QueryError error={prompts.error} />
      ) : !prompts.data ? (
        <Skeleton className="h-96" />
      ) : (
        groups(prompts.data, graphs.data).map((group) => (
          <section key={group.key} className="space-y-2">
            <div className="flex items-baseline gap-3">
              <h2 className="font-mono text-sm font-semibold">{group.title}</h2>
              <p className="min-w-0 truncate text-xs text-muted-foreground">{group.summary}</p>
            </div>
            <div className="scroll-thin overflow-x-auto rounded-lg border bg-background">
              {/* fixed widths: the columns line up from one graph's table to the next */}
              <table className="w-full min-w-[56rem] table-fixed text-sm">
                <colgroup>
                  <col />
                  <col className="w-28" />
                  <col className="w-36" />
                  <col className="w-40" />
                  <col className="w-20" />
                  <col className="w-52" />
                </colgroup>
                <thead className="text-left text-xs text-muted-foreground">
                  <tr>
                    <th className="px-3 py-2 font-medium">prompt</th>
                    <th className="px-3 py-2 font-medium">version</th>
                    <th className="px-3 py-2 font-medium">nodes</th>
                    <th className="px-3 py-2 font-medium">output schema</th>
                    <th className="px-3 py-2 text-right font-medium">calls</th>
                    <th className="px-3 py-2 font-medium">last used</th>
                  </tr>
                </thead>
                <tbody>
                  {group.prompts.map((p) => (
                    <Row key={p.name} prompt={p} onOpen={() => show(p.name)} selected={p.name === open} />
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        ))
      )}
      <p className="text-xs text-muted-foreground">
        Calls count every version of a file since the call log exists (TC.4): matched by the run&apos;s graph and node, or,
        for a prompt sent as an extra message, by that message&apos;s opening. The eval baseline runs outside it.
      </p>

      <PromptSheet name={open} onClose={() => show(null)} />
    </div>
  );
}
