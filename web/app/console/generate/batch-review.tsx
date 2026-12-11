"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, CornerDownRight, PackageCheck, Pencil, RotateCcw, Upload, X } from "lucide-react";
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { InfoChip } from "@/components/kit/info-chip";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { actionTitle } from "@/lib/account";
import { cn } from "@/lib/utils";
import { READ_ONLY_HOVER, useCanAct } from "../_components/can-act";
import { GEN_ACTION, GenBlock, GenModelChip, GenText } from "@/components/generated";
import { AfterLoad } from "./after-load";
import {
  CHANNELS,
  generateApi,
  type Batch,
  type BatchSummary,
  type Channel,
  type GenItem,
  type LoadReport,
  type ReviewStatus,
  type ReviewUpdate,
} from "./api";

/*
 * One batch: its items to accept, edit or reject (saved in the batch file at each click), then « Load accepted »
 * into the channels, which starts Ingest; the analysis follows on demand (`after-load.tsx`). Labels and numbers are
 * code's (neutral); the text and the stated need are the generator model's (amber, never René's violet).
 */

const DOT: Record<ReviewStatus, string> = { pending: "bg-dot-off", accepted: "bg-ok-dot", rejected: "bg-bad-dot" };
const DOOR: Record<Channel, string> = {
  email: "an e-mail to the support inbox (Mailpit)",
  intake: "a Plane intake ticket",
  comment: "a Plane comment under its backlog item",
  inapp: "an in-app drop in storage",
};

const countWords = (text: string) => text.split(/\s+/).filter(Boolean).length;

function Meta({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-[11px] tracking-wide text-muted-foreground uppercase">{label}</dt>
      <dd className="truncate text-sm">{children}</dd>
    </div>
  );
}

function ItemDetail({
  item,
  pending,
  onReview,
}: {
  item: GenItem;
  pending: boolean;
  onReview: (update: ReviewUpdate) => void;
}) {
  const canAct = useCanAct();
  const [editing, setEditing] = useState(false);
  const [subject, setSubject] = useState(item.subject ?? "");
  const [body, setBody] = useState(item.body);
  const words = countWords(editing ? body : item.body);
  const [min, max] = item.words;
  const locked = item.loaded_at !== null;
  const { labels } = item;

  const decide = (status: ReviewStatus) =>
    onReview(
      editing
        ? { status, body, ...(item.subject !== null ? { subject } : {}) }
        : { status },
    );

  return (
    <div className="space-y-4 rounded-lg border bg-background p-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-mono text-sm font-semibold">{item.id}</span>
        <InfoChip>{item.channel}</InfoChip>
        <InfoChip>{labels.kind}</InfoChip>
        {labels.flags.map((f) => (
          <Badge key={f} variant="destructive">
            {f}
          </Badge>
        ))}
        {item.redrafted && (
          <InfoChip title="Passed the checks on the second draft">
            redrafted
          </InfoChip>
        )}
        {item.review.edited && <InfoChip>edited</InfoChip>}
        <span className="ml-auto inline-flex items-center gap-1.5 text-xs text-muted-foreground">
          <span className={cn("size-2 rounded-full", DOT[item.review.status])} />
          {locked ? `loaded ${new Date(item.loaded_at as string).toLocaleString()}` : item.review.status}
        </span>
      </div>

      <dl className="grid grid-cols-2 gap-x-4 gap-y-2 md:grid-cols-4">
        <Meta label="Expected outcome">
          <span className="font-mono text-xs">{labels.expected_outcome}</span>
        </Meta>
        <Meta label="Module">
          <span className="font-mono text-xs">{labels.module}</span>
        </Meta>
        <Meta label="Account">
          {item.account_name} <span className="text-muted-foreground">({item.account_id})</span>
          {item.new_account && <span className="text-muted-foreground"> · new</span>}
        </Meta>
        <Meta label="Segment">{labels.segment}</Meta>
        <Meta label="Author">
          {item.author.name}
          {item.author.new && <span className="text-muted-foreground"> · new</span>}
        </Meta>
        <Meta label="Role">
          {item.author.role}
          {item.author.persona && <span className="text-muted-foreground"> · {item.author.persona}</span>}
        </Meta>
        <Meta label="Written">
          {item.days_ago} d ago · {item.time}
        </Meta>
        <Meta label="Sentiment · urgency">
          {labels.sentiment} · {labels.urgency}
        </Meta>
        <Meta label="Words">
          <span className={cn((words < min || words > max) && "font-semibold text-bad")}>{words}</span>{" "}
          <span className="text-muted-foreground">
            / {min}–{max}
          </span>
        </Meta>
        <Meta label="Backlog match">
          <span className="font-mono text-xs">{labels.backlog_match ?? "—"}</span>
        </Meta>
      </dl>

      <div className="text-sm">
        <span className="text-[11px] tracking-wide text-muted-foreground uppercase">Need</span>
        <p>
          <GenText>{labels.need}</GenText>
        </p>
      </div>

      {item.warnings.length > 0 && (
        <ul className="space-y-0.5 rounded-md border border-warn-line bg-warn-subtle px-3 py-2 text-xs text-warn">
          {item.warnings.map((w) => (
            <li key={w}>{w}</li>
          ))}
        </ul>
      )}

      {editing ? (
        <div lang="fr" className="space-y-2">
          {item.subject !== null && <Input value={subject} onChange={(e) => setSubject(e.target.value)} aria-label="Subject" />}
          <Textarea value={body} onChange={(e) => setBody(e.target.value)} rows={8} aria-label="Body" className="scroll-thin" />
          <p className="text-xs text-muted-foreground">Saving runs the checks again; what they find shows as warnings.</p>
        </div>
      ) : (
        <GenBlock>
          <article lang="fr">
            {item.comment_on_title && (
              <p className="mb-2 flex items-center gap-1 text-xs text-muted-foreground">
                <CornerDownRight className="size-3" aria-hidden /> Comment under{" "}
                <span className="font-medium text-foreground">{item.comment_on_title}</span>
                <span className="font-mono">({item.comment_on})</span>
              </p>
            )}
            {item.subject && <p className="mb-2 font-semibold">{item.subject}</p>}
            <p className="text-[15px] leading-relaxed whitespace-pre-wrap">{item.body}</p>
          </article>
        </GenBlock>
      )}

      {locked ? (
        <p className="text-xs text-muted-foreground">Loaded into its channel: the text stays as sent.</p>
      ) : (
        <div className="flex flex-wrap items-center gap-2 border-t pt-3" title={actionTitle(canAct)}>
          <Button
            className={cn("bg-emerald-600 text-white hover:bg-emerald-700", item.review.status === "accepted" && "ring-2 ring-foreground/40 ring-offset-2")}
            disabled={pending}
            onClick={() => decide("accepted")}
          >
            <Check aria-hidden /> {editing ? "Save and accept" : "Accept"}
          </Button>
          <Button
            className={cn("bg-red-600 text-white hover:bg-red-700", item.review.status === "rejected" && "ring-2 ring-foreground/40 ring-offset-2")}
            disabled={pending}
            onClick={() => decide("rejected")}
          >
            <X aria-hidden /> Reject
          </Button>
          {editing ? (
            <Button variant="ghost" disabled={pending} onClick={() => setEditing(false)}>
              Cancel edit
            </Button>
          ) : (
            <Button variant="outline" disabled={pending} onClick={() => setEditing(true)}>
              <Pencil aria-hidden /> Edit
            </Button>
          )}
          {item.review.status !== "pending" && !editing && (
            <Button variant="ghost" disabled={pending} onClick={() => decide("pending")}>
              <RotateCcw aria-hidden /> Reset
            </Button>
          )}
        </div>
      )}
    </div>
  );
}

/** What the load wrote, per channel, then the ingest it started and the analysis on demand. */
function LoadResult({ report }: { report: LoadReport }) {
  const rows: [string, { written: number; already: number }][] = [
    ["accounts", report.accounts],
    ...CHANNELS.map((c) => [c, report[c]] as [string, { written: number; already: number }]),
  ];
  return (
    <div className="space-y-3">
      <div role="status" className="space-y-2 rounded-lg border border-ok-line bg-ok-subtle px-4 py-3 text-sm">
        <p className="flex items-center gap-2 font-medium text-ok">
          <PackageCheck className="size-4" aria-hidden /> {report.loaded.length} item{report.loaded.length > 1 ? "s" : ""}{" "}
          in their channels
        </p>
        <p className="font-mono text-xs tabular-nums">
          {rows.map(([name, c]) => `${name} +${c.written}${c.already ? ` (${c.already} already)` : ""}`).join(" · ")}
        </p>
        <p className="text-xs">{report.next}</p>
      </div>
      <AfterLoad ingest={report.ingest} />
    </div>
  );
}

export function BatchReview({ batch, summaries, onPick }: { batch: Batch; summaries: BatchSummary[]; onPick: (id: string) => void }) {
  const queryClient = useQueryClient();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [confirm, setConfirm] = useState(false);
  const canAct = useCanAct();
  const selected = batch.items.find((i) => i.id === selectedId) ?? batch.items[0] ?? null;

  const review = useMutation({
    mutationFn: ({ id, update }: { id: string; update: ReviewUpdate }) => generateApi.review(batch.batch, id, update),
    onSuccess: (item) => {
      queryClient.setQueryData<Batch>(["generate", "batch", batch.batch], (old) =>
        old && { ...old, items: old.items.map((i) => (i.id === item.id ? item : i)) },
      );
      void queryClient.invalidateQueries({ queryKey: ["generate", "batches"] });
      const at = batch.items.findIndex((i) => i.id === item.id);
      const next = batch.items.slice(at + 1).find((i) => i.review.status === "pending");
      if (next && item.review.status !== "pending") setSelectedId(next.id);
    },
  });
  const load = useMutation({
    mutationFn: () => generateApi.load(batch.batch),
    onSuccess: () => {
      for (const queryKey of [["generate", "batch", batch.batch], ["generate", "batches"]])
        void queryClient.invalidateQueries({ queryKey });
    },
  });

  const toLoad = batch.items.filter((i) => i.review.status === "accepted" && i.loaded_at === null);
  const by = (s: ReviewStatus) => batch.items.filter((i) => i.review.status === s).length;
  const tokens = batch.usage.input_tokens !== null && batch.usage.output_tokens !== null
    ? `${batch.usage.input_tokens.toLocaleString("en")} in · ${batch.usage.output_tokens.toLocaleString("en")} out`
    : "tokens not reported";

  return (
    <section className="overflow-hidden rounded-xl border bg-background" aria-label="Batch review">
      <header className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b px-4 py-3">
        <h2 className="text-sm font-semibold">Review</h2>
        <select
          aria-label="Batch"
          value={batch.batch}
          onChange={(e) => onPick(e.target.value)}
          className="h-8 max-w-full rounded-md border bg-background px-2 font-mono text-xs"
        >
          {summaries.map((b) => (
            <option key={b.batch} value={b.batch}>
              {b.batch} · {b.items} items · {b.accepted} accepted{b.loaded ? ` · ${b.loaded} loaded` : ""}
            </option>
          ))}
        </select>
        <span className="flex gap-3 text-xs text-muted-foreground tabular-nums">
          {(["accepted", "rejected", "pending"] as const).map((s) => (
            <span key={s} className="inline-flex items-center gap-1">
              <span className={cn("size-2 rounded-full", DOT[s])} /> {by(s)} {s}
            </span>
          ))}
        </span>
        <Button
          className={cn("ml-auto", GEN_ACTION, !canAct && READ_ONLY_HOVER)}
          disabled={toLoad.length === 0 || load.isPending || !canAct}
          title={actionTitle(canAct)}
          onClick={() => setConfirm(true)}
        >
          <Upload aria-hidden /> Load accepted ({toLoad.length})
        </Button>
      </header>

      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 border-b bg-muted/20 px-4 py-2 text-xs text-muted-foreground tabular-nums">
        <GenModelChip provider={batch.provider} model={batch.model} />
        <span>
          {batch.usage.calls} calls · {tokens} · {batch.seconds.toFixed(1)} s
        </span>
        <span>
          seed {batch.settings.seed} · {batch.settings.injections} injection{batch.settings.injections === 1 ? "" : "s"} ·{" "}
          {Math.round(batch.settings.new_company_share * 100)} % new companies
        </span>
        <span className="font-mono">
          {Object.entries(batch.prompts)
            .map(([name, version]) => `${name} v${version}`)
            .join(" · ")}
        </span>
      </div>
      {batch.settings.instruction && (
        <p className="border-b px-4 py-2 text-xs">
          <span className="mr-2 text-[11px] tracking-wide text-muted-foreground uppercase">Instruction</span>
          <q lang="fr">{batch.settings.instruction}</q>
        </p>
      )}

      {(batch.accounts.length > 0 || batch.dropped.length > 0) && (
        <div className="grid gap-3 border-b px-4 py-3 text-xs md:grid-cols-2">
          {batch.accounts.length > 0 && (
            <div className="space-y-1">
              <p className="text-[11px] tracking-wide text-muted-foreground uppercase">New companies (fictional)</p>
              <ul className="space-y-0.5">
                {batch.accounts.map((a) => (
                  <li key={a.id}>
                    <span className="font-medium">{a.name}</span>{" "}
                    <span className="text-muted-foreground">
                      <span lang="fr">{a.industry}</span>, {a.city} · {a.domain} · {a.plan}, {a.seats} seats, {a.mrr} €/month
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {batch.dropped.length > 0 && (
            <div className="space-y-1">
              <p className="text-[11px] tracking-wide text-muted-foreground uppercase">Dropped by the checks (twice)</p>
              <ul className="space-y-0.5 text-warn">
                {batch.dropped.map((d) => (
                  <li key={d.id}>
                    <span className="font-mono">{d.id}</span> {d.channel} · {d.kind}: <span lang="fr">{d.reasons.join("; ")}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      <div className="space-y-4 p-4">
        {load.data && <LoadResult report={load.data} />}
        {load.error && <p className="text-xs text-bad">Load refused: {load.error.message}</p>}
        {review.error && <p className="text-xs text-bad">Not saved: {review.error.message}</p>}
        {batch.items.length === 0 ? (
          <p className="text-sm text-muted-foreground">Every item of this batch was dropped by the checks.</p>
        ) : (
          <div className="grid gap-4 lg:grid-cols-[20rem_1fr]">
            <div className="scroll-thin max-h-[70vh] overflow-y-auto rounded-lg border bg-background">
              {batch.items.map((i) => (
                <button
                  key={i.id}
                  onClick={() => setSelectedId(i.id)}
                  className={cn(
                    "block w-full border-b px-3 py-2 text-left last:border-b-0 hover:bg-muted/60",
                    selected?.id === i.id && "bg-muted",
                  )}
                >
                  <div className="flex items-center gap-2 text-xs">
                    <span className={cn("size-2 shrink-0 rounded-full", DOT[i.review.status])} />
                    <span className="font-mono">{i.id}</span>
                    <span className="text-muted-foreground">{i.channel}</span>
                    {i.loaded_at && <PackageCheck className="size-3 text-ok" aria-label="loaded" />}
                    {i.warnings.length > 0 && <span className="size-1.5 rounded-full bg-warn-dot" title="warnings" />}
                    <span className="ml-auto truncate text-muted-foreground">{i.labels.kind}</span>
                  </div>
                  <p lang="fr" className="mt-0.5 line-clamp-2 text-sm">
                    {i.subject ?? i.body}
                  </p>
                </button>
              ))}
            </div>
            {selected && (
              <ItemDetail
                key={`${selected.id}-${selected.review.at ?? ""}`}
                item={selected}
                pending={review.isPending || !canAct}
                onReview={(update) => review.mutate({ id: selected.id, update })}
              />
            )}
          </div>
        )}
      </div>

      <Dialog open={confirm} onOpenChange={setConfirm}>
        <DialogContent closeLabel="Close">
          <DialogHeader>
            <DialogTitle>Load {toLoad.length} accepted item{toLoad.length > 1 ? "s" : ""}?</DialogTitle>
            <DialogDescription>
              Each goes to its channel the way a customer would send it, tagged{" "}
              <code className="font-mono">cadenza-generated</code>. Idempotent: what is already there is kept.
            </DialogDescription>
          </DialogHeader>
          <ul className="space-y-1 text-xs">
            {batch.accounts.some((a) => toLoad.some((i) => i.account_id === a.id)) && (
              <li>
                <span className="font-mono">accounts</span> · the new companies, in our database first
              </li>
            )}
            {CHANNELS.map((c) => {
              const n = toLoad.filter((i) => i.channel === c).length;
              return n > 0 ? (
                <li key={c}>
                  <span className="font-mono">{c}</span> · {n} × {DOOR[c]}
                </li>
              ) : null;
            })}
          </ul>
          <p className="text-xs text-muted-foreground">Ingest then starts by itself; the analysis waits for your go.</p>
          <DialogFooter>
            <Button variant="outline" onClick={() => setConfirm(false)}>
              Cancel
            </Button>
            <Button
              className={GEN_ACTION}
              onClick={() => {
                setConfirm(false);
                load.mutate();
              }}
            >
              <Upload aria-hidden /> Load
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </section>
  );
}
