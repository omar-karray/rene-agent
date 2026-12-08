"use client";

import { useQuery } from "@tanstack/react-query";
import { ShieldAlert } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import { api, runHref, type CallRef, type PromptDetail, type SlotView } from "../_lib/api";
import { QueryError } from "../_components/status";
import { graphHref } from "../runs/actions";
import { ObjectKey } from "@/components/object-key";
import { formatKey } from "@/lib/keys";

/** A note as written in the code or the file: its `code spans` set in monospace. */
export function Prose({ text }: { text: string }) {
  return text.split("`").map((piece, i) =>
    i % 2 === 1 ? (
      <code key={i} className="font-mono text-[0.95em]">
        {piece}
      </code>
    ) : (
      piece
    ),
  );
}

function when(at: string): string {
  return new Date(at).toLocaleString(undefined, { dateStyle: "short", timeStyle: "short" });
}

/** « RUN-61 · 04/12/2026 15:20 »: a call's run and time, linking to the Runs tab with that run and its node open. */
export function CallLink({ call, className }: { call: CallRef; className?: string }) {
  return (
    <Link
      href={runHref(call.run_id, call.node)}
      onClick={(e) => e.stopPropagation()}
      title={`Open ${formatKey("run", call.run_id)}, node ${call.node}, in Runs`}
      className={cn("whitespace-nowrap underline-offset-2 hover:underline", className)}
    >
      <ObjectKey type="run" id={call.run_id} />
      <span className="text-muted-foreground"> · {when(call.at)}</span>
    </Link>
  );
}

// ── the template, its slots highlighted ──────────────────────────────────────────────────────────────────

/** Trusted context (system part) neutral; data (user part) amber when it is customer text, dashed otherwise. */
function slotTone(slot: SlotView | undefined): string {
  if (!slot || slot.part === "system") return "bg-muted text-foreground ring-1 ring-border";
  if (slot.customer) return "bg-warn-subtle text-warn ring-1 ring-warn-line";
  return "text-foreground ring-1 ring-border ring-dashed";
}

function slotTitle(slot: SlotView | undefined): string {
  if (!slot || slot.part === "system") return "Trusted context, filled by code (system part)";
  const where = slot.delimiter === "message" ? "its own message" : slot.delimiter ? `inside <${slot.delimiter}>` : "";
  const who = slot.customer ? "Customer text: untrusted data, never instructions (rule 11)" : "Data, never instructions";
  return [who, slot.source, where].filter(Boolean).join(" · ");
}

/** The file's text as written: `{slot}` marked by what it carries, and the delimiters of customer text in amber. */
function Template({ text, slots, part }: { text: string; slots: SlotView[]; part: "system" | "user" }) {
  const mine = slots.filter((s) => s.part === part);
  const tags = mine.filter((s) => s.customer && s.delimiter && s.delimiter !== "message").map((s) => s.delimiter);
  const pattern = new RegExp(`(\\{[a-z_]+\\})${tags.length ? `|(</?(?:${tags.join("|")})\\b[^>]*>)` : ""}`, "g");
  const pieces: ReactNode[] = [];
  let last = 0;
  for (const match of text.matchAll(pattern)) {
    const at = match.index ?? 0;
    if (at > last) pieces.push(text.slice(last, at));
    if (match[1]) {
      const slot = mine.find((s) => `{${s.name}}` === match[1]);
      // customer text the file does not wrap itself: code renders it in its own blocks
      const byCode = slot?.customer && slot.delimiter && !text.includes(`<${slot.delimiter}`) ? slot.delimiter : null;
      pieces.push(
        <span key={at} title={slotTitle(slot)} className={cn("rounded px-1 font-semibold", slotTone(slot))}>
          {match[1]}
        </span>,
      );
      if (byCode)
        pieces.push(
          <span key={`${at}-code`} className="ml-2 font-sans text-[11px] text-warn">
            {`each in <${byCode}>, written by code`}
          </span>,
        );
    } else {
      pieces.push(
        <span key={at} className="text-warn">
          {match[0]}
        </span>,
      );
    }
    last = at + match[0].length;
  }
  pieces.push(text.slice(last));
  return (
    <pre
      lang="fr"
      className="scroll-thin max-h-[32rem] overflow-auto rounded-md border bg-background p-3 font-mono text-[12px] leading-relaxed break-words whitespace-pre-wrap"
    >
      {pieces}
    </pre>
  );
}

function Section({ title, aside, children }: { title: string; aside?: ReactNode; children: ReactNode }) {
  return (
    <section className="space-y-2">
      <div className="flex items-baseline gap-2">
        <h3 className="text-[11px] font-medium tracking-wide text-muted-foreground uppercase">{title}</h3>
        {aside && <span className="text-xs text-muted-foreground">{aside}</span>}
      </div>
      {children}
    </section>
  );
}

function SlotTable({ slots }: { slots: SlotView[] }) {
  if (slots.length === 0) return <p className="text-xs text-muted-foreground">No slot: the text is sent as written.</p>;
  return (
    <table className="w-full text-xs">
      <thead className="text-left text-muted-foreground">
        <tr>
          <th className="pb-1 font-medium">slot</th>
          <th className="pb-1 font-medium">part</th>
          <th className="pb-1 font-medium">carries</th>
          <th className="pb-1 font-medium">delimited by</th>
        </tr>
      </thead>
      <tbody>
        {slots.map((s) => (
          <tr key={`${s.part}-${s.name}`} className="border-t align-top">
            <td className="py-1 pr-3">
              <span title={slotTitle(s)} className={cn("rounded px-1 font-mono", slotTone(s))}>
                {`{${s.name}}`}
              </span>
            </td>
            <td className="py-1 pr-3 text-muted-foreground">{s.part}</td>
            <td className="py-1 pr-3">
              {s.part === "system" ? (
                <span className="text-muted-foreground">trusted context, filled by code</span>
              ) : (
                <span className={cn(s.customer && "text-warn")}>
                  {s.customer && <ShieldAlert className="mr-1 -mt-0.5 inline size-3" aria-label="untrusted" />}
                  {s.source}
                  {s.customer && " · untrusted"}
                </span>
              )}
            </td>
            <td className="py-1 font-mono">
              {s.delimiter === "message" ? (
                <span className="font-sans">its own message</span>
              ) : s.delimiter ? (
                `<${s.delimiter}>`
              ) : (
                <span className="font-sans text-muted-foreground">—</span>
              )}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const MATCHED = {
  node: "matched by the run's graph and node",
  message: "matched by the opening of the message it is sent as",
} as const;

function Detail({ prompt }: { prompt: PromptDetail }) {
  const where = prompt.graph ? (
    <>
      <Link href={graphHref(prompt.graph)} className="font-mono underline-offset-2 hover:underline">
        {prompt.graph}
      </Link>
      {" · "}
      <span className="font-mono">{prompt.nodes.join(", ")}</span>
    </>
  ) : prompt.scope === "shared" ? (
    "any node with a structured call"
  ) : (
    "the eval baseline, outside the product"
  );
  return (
    <div className="space-y-6">
      <dl className="grid grid-cols-[8rem_1fr] gap-x-4 gap-y-1.5 text-sm">
        <dt className="text-muted-foreground">used by</dt>
        <dd>{where}</dd>
        <dt className="text-muted-foreground">sent as</dt>
        <dd>
          {prompt.sent_as === "instructions"
            ? "instructions (system part), then the user message"
            : "an extra human message inside another prompt's call"}
        </dd>
        <dt className="text-muted-foreground">answer</dt>
        <dd>
          {prompt.schema_name && <span className="mr-2 font-mono">{prompt.schema_name}</span>}
          <span className="text-muted-foreground">
            <Prose text={prompt.note} />
          </span>
        </dd>
        <dt className="text-muted-foreground">calls</dt>
        <dd>
          {prompt.calls === null ? (
            <span className="text-muted-foreground">outside the call log</span>
          ) : (
            <>
              <span className="tabular-nums">{prompt.calls.toLocaleString()}</span>
              <span className="text-muted-foreground"> · {prompt.matched_by && MATCHED[prompt.matched_by]}, every version</span>
            </>
          )}
        </dd>
      </dl>

      <Section
        title="Instructions · system part"
        aside={prompt.sent_as === "message" && prompt.system !== null ? "not sent: only the user part goes out" : undefined}
      >
        {prompt.system === null ? (
          <p className="text-xs text-muted-foreground">None: the whole file is one message, sent as is.</p>
        ) : (
          <div className={cn(prompt.sent_as === "message" && "opacity-60")}>
            <Template text={prompt.system} slots={prompt.slots} part="system" />
          </div>
        )}
      </Section>

      <Section title="User template" aside="amber: customer text, untrusted data (rule 11)">
        <Template text={prompt.user} slots={prompt.slots} part="user" />
      </Section>

      <Section title="Slots">
        <SlotTable slots={prompt.slots} />
      </Section>

      <Section title="History" aside={prompt.version ? `v${prompt.version}, from the file's notes` : undefined}>
        {prompt.history.length === 0 ? (
          <p className="text-xs text-warn">No version header and no notes: this file is sent as is.</p>
        ) : (
          <ul className="space-y-1.5 text-xs leading-relaxed" lang="fr">
            {prompt.history.map((line, i) => {
              const [head, ...rest] = line.split(":");
              return (
                <li key={i} className="border-l-2 pl-2">
                  <span className="font-mono font-medium">{head}</span>
                  {rest.length > 0 && (
                    <span className="text-muted-foreground">
                      :<Prose text={rest.join(":")} />
                    </span>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </Section>

      <Section title="Output schema">
        {prompt.output_schema ? (
          <details className="rounded-md border bg-background">
            <summary className="cursor-pointer px-3 py-2 font-mono text-xs">
              {prompt.schema_name} · JSON schema
            </summary>
            <pre className="scroll-thin max-h-96 overflow-auto border-t p-3 text-[11px] leading-relaxed">
              {JSON.stringify(prompt.output_schema, null, 2)}
            </pre>
          </details>
        ) : (
          <p className="text-xs text-muted-foreground">
            <Prose text={prompt.note} />
          </p>
        )}
      </Section>

      <Section
        title="Last calls"
        aside={prompt.recent_calls.length > 0 ? "newest first; each opens the run and its node in Runs" : undefined}
      >
        {prompt.recent_calls.length === 0 ? (
          <p className="text-xs text-muted-foreground">
            {prompt.calls === null ? "Not logged: it runs outside the graphs." : "None in the call log."}
          </p>
        ) : (
          <ul className="divide-y rounded-md border bg-background text-xs">
            {prompt.recent_calls.map((call) => (
              <li key={call.call_id}>
                <Link
                  href={runHref(call.run_id, call.node)}
                  className="flex items-center gap-3 px-3 py-1.5 hover:bg-muted/50"
                  title={`Open ${formatKey("run", call.run_id)}, node ${call.node}, in Runs`}
                >
                  <ObjectKey type="run" id={call.run_id} className="w-16" />
                  <span className="w-20 font-mono text-muted-foreground">{call.graph}</span>
                  <span className="font-mono">{call.node}</span>
                  <span className="text-muted-foreground tabular-nums">call {call.seq}</span>
                  <span className="ml-auto text-muted-foreground tabular-nums">{when(call.at)}</span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Section>
    </div>
  );
}

/** The side panel of one prompt (`?name=`): fetched when opened. */
export function PromptSheet({ name, onClose }: { name: string | null; onClose: () => void }) {
  const prompt = useQuery({
    queryKey: ["prompt", name],
    queryFn: () => api.prompt(name ?? ""),
    enabled: name !== null,
  });
  const data = prompt.data;
  return (
    <Sheet open={name !== null} onOpenChange={(open) => !open && onClose()}>
      {/* wide enough for the files' ~110-column lines to keep their own breaks */}
      <SheetContent className="w-full gap-0 p-0 data-[side=right]:sm:max-w-5xl">
        <SheetHeader className="gap-1 border-b p-5 pr-14">
          <SheetTitle className="flex items-center gap-2 font-mono text-base">
            {name}
            {data && (
              <span className="rounded border px-1.5 py-0.5 text-[11px] leading-none font-medium">
                {data.version ? `v${data.version}` : <span className="text-warn">unversioned</span>}
              </span>
            )}
          </SheetTitle>
          <SheetDescription className="text-xs">
            <code className="font-mono">api/app/prompts/{name}.md</code> · read-only: it changes in git, then{" "}
            <code className="font-mono">make eval</code>.
          </SheetDescription>
        </SheetHeader>
        <div className="scroll-thin flex-1 overflow-y-auto p-5">
          {prompt.error ? (
            <QueryError error={prompt.error} />
          ) : data && data.name === name ? (
            <Detail prompt={data} />
          ) : (
            <Skeleton className="h-96" />
          )}
        </div>
      </SheetContent>
    </Sheet>
  );
}
