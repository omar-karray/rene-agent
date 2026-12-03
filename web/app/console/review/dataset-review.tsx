"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Pencil, X } from "lucide-react";
import { useEffect, useEffectEvent, useMemo, useRef, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";
import { api, type Dataset, type Decision, type Item } from "../_lib/api";
import { QueryError } from "../_components/status";

type StatusFilter = "all" | "unreviewed" | Decision;

const DECISIONS: { id: Decision; label: string; key: string; icon: typeof Check; tone: string }[] = [
  { id: "ok", label: "OK", key: "1", icon: Check, tone: "bg-emerald-600 text-white hover:bg-emerald-700" },
  { id: "fix", label: "Fix", key: "2", icon: Pencil, tone: "bg-amber-500 text-white hover:bg-amber-600" },
  { id: "reject", label: "Reject", key: "3", icon: X, tone: "bg-red-600 text-white hover:bg-red-700" },
];

const DOT: Record<Decision, string> = { ok: "bg-emerald-500", fix: "bg-amber-500", reject: "bg-red-500" };

/** Same rule as the generator's word check: whitespace-separated tokens. */
const countWords = (text: string) => text.split(/\s+/).filter(Boolean).length;

function Select<T extends string>({
  value,
  onChange,
  options,
  label,
}: {
  value: T;
  onChange: (v: T) => void;
  options: { value: T; label: string }[];
  label: string;
}) {
  return (
    <select
      aria-label={label}
      value={value}
      onChange={(e) => onChange(e.target.value as T)}
      className="h-8 rounded-md border bg-background px-2 text-sm"
    >
      {options.map((o) => (
        <option key={o.value} value={o.value}>
          {o.label}
        </option>
      ))}
    </select>
  );
}

function Meta({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-[11px] tracking-wide text-muted-foreground uppercase">{label}</dt>
      <dd className="truncate text-sm">{children}</dd>
    </div>
  );
}

function Detail({ item, onDecide, pending }: { item: Item; onDecide: (d: Decision | null, note: string) => void; pending: boolean }) {
  const [note, setNote] = useState(item.review?.note ?? "");
  const words = countWords(item.body);
  const [min, max] = item.words;
  const outOfBand = words < min || words > max;

  return (
    <Card className="h-full">
      <CardHeader className="gap-2">
        <CardTitle className="flex flex-wrap items-center gap-2">
          <span className="font-mono">{item.id}</span>
          <Badge variant="outline">{item.channel}</Badge>
          <Badge variant="secondary">{item.theme_label}</Badge>
          {item.flags.map((f) => (
            <Badge key={f} variant="destructive">
              {f}
            </Badge>
          ))}
          {item.review && (
            <span className="ml-auto inline-flex items-center gap-1.5 text-xs font-normal text-muted-foreground">
              <span className={cn("size-2 rounded-full", DOT[item.review.decision])} />
              {item.review.decision} · {new Date(item.review.at).toLocaleString()}
            </span>
          )}
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-5">
        <dl className="grid grid-cols-2 gap-x-4 gap-y-2 md:grid-cols-4">
          <Meta label="Gold kind">
            <span className="font-medium">{item.kind}</span>
          </Meta>
          <Meta label="Expected outcome">{item.expected_outcome}</Meta>
          <Meta label="Signal">{item.signal ?? "—"}</Meta>
          <Meta label="Theme id">
            <span className="font-mono text-xs">{item.theme}</span>
          </Meta>
          <Meta label="Account">
            {item.account_name} <span className="text-muted-foreground">({item.account_id})</span>
          </Meta>
          <Meta label="Plan · segment">
            {item.plan} · {item.segment}
          </Meta>
          <Meta label="Industry">{item.industry}</Meta>
          <Meta label="Days ago">{item.days_ago}</Meta>
          <Meta label="Author">
            {item.author.name}
            {item.author.internal && <span className="text-muted-foreground"> (internal)</span>}
          </Meta>
          <Meta label="Role · persona">
            {item.author.role}
            {item.author.persona && <span className="text-muted-foreground"> · {item.author.persona}</span>}
          </Meta>
          <Meta label="Sentiment · urgency">
            {item.sentiment} · {item.urgency}
          </Meta>
          <Meta label="Words">
            <span className={cn(outOfBand && "font-semibold text-red-600")}>
              {words}
            </span>{" "}
            <span className="text-muted-foreground">
              / {min}–{max}
            </span>
          </Meta>
        </dl>

        {item.facts.length > 0 && (
          <div>
            <h3 className="mb-1 text-[11px] tracking-wide text-muted-foreground uppercase">Must cover</h3>
            <ul lang="fr" className="list-disc space-y-0.5 pl-5 text-sm">
              {item.facts.map((f) => (
                <li key={f}>{f}</li>
              ))}
            </ul>
          </div>
        )}

        <article lang="fr" className="rounded-lg border bg-background p-4">
          {item.comment_on_title && (
            <p className="mb-2 text-xs text-muted-foreground">
              Comment under: <span className="font-medium text-foreground">{item.comment_on_title}</span>
            </p>
          )}
          {item.subject && <p className="mb-3 font-semibold">{item.subject}</p>}
          <p className="text-[15px] leading-relaxed whitespace-pre-wrap">{item.body}</p>
        </article>

        <div className="space-y-2">
          <Textarea
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Note (what to fix, why reject)…"
            rows={2}
          />
          <div className="flex flex-wrap items-center gap-2">
            {DECISIONS.map((d) => (
              <Button
                key={d.id}
                className={cn(d.tone, item.review?.decision === d.id && "ring-2 ring-offset-2 ring-foreground/40")}
                disabled={pending}
                onClick={() => onDecide(d.id, note)}
              >
                <d.icon /> {d.label}
                <kbd className="ml-1 rounded bg-white/20 px-1 font-mono text-[10px]">{d.key}</kbd>
              </Button>
            ))}
            {item.review && (
              <Button variant="ghost" disabled={pending} onClick={() => onDecide(null, "")}>
                Clear
              </Button>
            )}
            <span className="ml-auto text-xs text-muted-foreground">
              <kbd className="font-mono">j</kbd>/<kbd className="font-mono">k</kbd> next/previous
            </span>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

export function DatasetReview() {
  const queryClient = useQueryClient();
  const query = useQuery({ queryKey: ["dataset"], queryFn: api.dataset });
  const [theme, setTheme] = useState("all");
  const [channel, setChannel] = useState("all");
  const [status, setStatus] = useState<StatusFilter>("unreviewed");
  const [search, setSearch] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const listRef = useRef<HTMLDivElement>(null);

  const items = useMemo(() => query.data?.items ?? [], [query.data]);
  const themes = useMemo(
    () => [...new Map(items.map((i) => [i.theme, i.theme_label])).entries()].sort((a, b) => a[1].localeCompare(b[1])),
    [items],
  );

  const visible = useMemo(() => {
    const needle = search.trim().toLowerCase();
    return items.filter(
      (i) =>
        (theme === "all" || i.theme === theme) &&
        (channel === "all" || i.channel === channel) &&
        (status === "all" ||
          (status === "unreviewed" ? !i.review : i.review?.decision === status)) &&
        (!needle ||
          i.id.toLowerCase().includes(needle) ||
          i.body.toLowerCase().includes(needle) ||
          (i.subject ?? "").toLowerCase().includes(needle) ||
          i.author.name.toLowerCase().includes(needle)),
    );
  }, [items, theme, channel, status, search]);

  // Keep the selection valid: an item judged under the "unreviewed" filter stays shown until we move on.
  const selected = items.find((i) => i.id === selectedId) ?? visible[0] ?? null;

  const mutation = useMutation({
    mutationFn: ({ id, decision, note }: { id: string; decision: Decision | null; note: string }) =>
      api.review(id, decision, note),
    onSuccess: (result, { id }) => {
      queryClient.setQueryData<Dataset>(["dataset"], (old) =>
        old && {
          progress: result.progress,
          items: old.items.map((i) => (i.id === id ? { ...i, review: result.review } : i)),
        },
      );
    },
  });

  const move = (step: number) => {
    if (!selected || visible.length === 0) return;
    const at = visible.findIndex((i) => i.id === selected.id);
    const next = visible[Math.min(Math.max(at + step, 0), visible.length - 1)];
    if (next) setSelectedId(next.id);
  };

  const decide = (decision: Decision | null, note: string) => {
    if (!selected) return;
    const at = visible.findIndex((i) => i.id === selected.id);
    const after = visible.slice(at + 1).find((i) => !i.review) ?? visible[at + 1];
    mutation.mutate(
      { id: selected.id, decision, note },
      { onSuccess: () => decision && after && setSelectedId(after.id) },
    );
  };

  // Keyboard: 1/2/3 judge (keeping the note already saved), j/k move. Ignored while typing.
  // useEffectEvent always sees the latest selection without re-binding the listener.
  const onKey = useEffectEvent((e: KeyboardEvent) => {
    const target = e.target as HTMLElement;
    if (target.closest("input, textarea, select") || e.metaKey || e.ctrlKey || e.altKey) return;
    const decision = DECISIONS.find((d) => d.key === e.key);
    if (decision && selected) decide(decision.id, selected.review?.note ?? "");
    else if (e.key === "j") move(1);
    else if (e.key === "k") move(-1);
    else return;
    e.preventDefault();
  });
  useEffect(() => {
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    listRef.current?.querySelector(`[data-id="${selected?.id}"]`)?.scrollIntoView({ block: "nearest" });
  }, [selected?.id]);

  if (query.error) return <QueryError error={query.error} />;
  if (!query.data) return <Skeleton className="h-[70vh]" />;

  const { progress } = query.data;
  const percent = progress.total ? Math.round((progress.reviewed / progress.total) * 100) : 0;

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div className="space-y-1">
          <h1 className="text-xl font-semibold tracking-tight">Dataset review</h1>
          <p className="text-sm text-muted-foreground">
            T2.2: read every generated text against its gold label. Verdicts are saved to{" "}
            <code className="font-mono text-xs">seed/review/decisions.json</code>.
          </p>
        </div>
        <div className="w-full space-y-1 md:w-80">
          <div className="flex justify-between text-sm">
            <span>
              {progress.reviewed} / {progress.total} reviewed
            </span>
            <span className="text-muted-foreground">{percent}%</span>
          </div>
          <Progress value={percent} />
          <div className="flex gap-3 text-xs text-muted-foreground">
            {DECISIONS.map((d) => (
              <span key={d.id} className="inline-flex items-center gap-1">
                <span className={cn("size-2 rounded-full", DOT[d.id])} /> {progress[d.id]} {d.label.toLowerCase()}
              </span>
            ))}
          </div>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <Select
          label="Status"
          value={status}
          onChange={setStatus}
          options={[
            { value: "unreviewed", label: "Unreviewed" },
            { value: "all", label: "All statuses" },
            { value: "ok", label: "OK" },
            { value: "fix", label: "Fix" },
            { value: "reject", label: "Reject" },
          ]}
        />
        <Select
          label="Theme"
          value={theme}
          onChange={setTheme}
          options={[{ value: "all", label: "All themes" }, ...themes.map(([value, label]) => ({ value, label }))]}
        />
        <Select
          label="Channel"
          value={channel}
          onChange={setChannel}
          options={[
            { value: "all", label: "All channels" },
            { value: "email", label: "E-mail" },
            { value: "intake", label: "Plane intake" },
            { value: "comment", label: "Plane comment" },
            { value: "inapp", label: "In-app" },
          ]}
        />
        <Input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search id, text, author…"
          className="h-8 w-64"
        />
        <span className="text-xs text-muted-foreground">{visible.length} shown</span>
      </div>

      <div className="grid gap-4 lg:grid-cols-[22rem_1fr]">
        <div ref={listRef} className="max-h-[75vh] overflow-y-auto rounded-lg border bg-background">
          {visible.length === 0 && <p className="p-4 text-sm text-muted-foreground">Nothing matches.</p>}
          {visible.map((i) => (
            <button
              key={i.id}
              data-id={i.id}
              onClick={() => setSelectedId(i.id)}
              className={cn(
                "block w-full border-b px-3 py-2 text-left last:border-b-0 hover:bg-muted/60",
                selected?.id === i.id && "bg-muted",
              )}
            >
              <div className="flex items-center gap-2 text-xs">
                <span className={cn("size-2 shrink-0 rounded-full", i.review ? DOT[i.review.decision] : "bg-zinc-200")} />
                <span className="font-mono">{i.id}</span>
                <span className="text-muted-foreground">{i.channel}</span>
                <span className="ml-auto truncate text-muted-foreground">{i.kind}</span>
              </div>
              <p lang="fr" className="mt-0.5 line-clamp-2 text-sm">
                {i.subject ?? i.body}
              </p>
            </button>
          ))}
        </div>
        {selected ? (
          <Detail key={selected.id} item={selected} onDecide={decide} pending={mutation.isPending} />
        ) : (
          <p className="text-sm text-muted-foreground">Select an item.</p>
        )}
      </div>
      {mutation.error && <QueryError error={mutation.error} />}
    </div>
  );
}
