"use client";

import { useQuery } from "@tanstack/react-query";
import { Circle, CircleCheck, CircleDot } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import { api, type Counts, type Task, type TaskStatus } from "../_lib/api";
import { Markdown } from "../_components/markdown";
import { QueryError } from "../_components/status";

const STATUS: Record<TaskStatus, { icon: typeof Circle; tone: string; label: string }> = {
  done: { icon: CircleCheck, tone: "text-ok", label: "done" },
  in_progress: { icon: CircleDot, tone: "text-warn-dot", label: "in progress" },
  open: { icon: Circle, tone: "text-muted-foreground/50", label: "open" },
};

/** Horizon tags of docs/TASKS.md: Core, Pro, Full, stretch. */
const HORIZON: Record<string, { label: string; tone: string }> = {
  C: { label: "Core", tone: "border-foreground/25 text-foreground/80" },
  P: { label: "Pro", tone: "border-info-dot/50 text-info" },
  F: { label: "Full", tone: "border-replay-dot/50 text-replay" },
  S: { label: "Stretch", tone: "border-border text-muted-foreground" },
};

const percentOf = (c: Counts) => (c.total ? Math.round((c.done / c.total) * 100) : 0);

function TaskRow({ task }: { task: Task }) {
  const status = STATUS[task.status];
  const horizon = task.horizon ? HORIZON[task.horizon] : null;
  return (
    <li className="flex items-start gap-2 py-1.5">
      <status.icon className={cn("mt-0.5 size-4 shrink-0", status.tone)} aria-label={status.label} />
      <span className="w-16 shrink-0 font-mono text-xs leading-5 font-medium">{task.id}</span>
      {horizon && (
        <Badge variant="outline" className={cn("shrink-0 px-1.5 font-mono text-[10px]", horizon.tone)} title={horizon.label}>
          {task.horizon}
        </Badge>
      )}
      <Markdown
        inline
        text={task.text}
        className={cn("min-w-0 text-sm leading-5", task.status === "done" && "text-muted-foreground")}
      />
    </li>
  );
}

export function TaskBoard() {
  const query = useQuery({ queryKey: ["tasks"], queryFn: api.tasks });

  if (query.error) return <QueryError error={query.error} />;
  if (!query.data) return <Skeleton className="h-[70vh]" />;

  const { phases, counts, next } = query.data;
  const percent = percentOf(counts);
  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div className="space-y-1">
          <h1 className="text-xl font-semibold tracking-tight">Tasks</h1>
          <p className="text-sm text-muted-foreground">
            Parsed from <code className="font-mono text-xs">docs/TASKS.md</code>. Horizons: C Core · P Pro · F Full · S
            stretch.
          </p>
        </div>
        <div className="w-full space-y-1 md:w-80">
          <div className="flex justify-between text-sm">
            <span>
              {counts.done} / {counts.total} done
            </span>
            <span className="text-muted-foreground">{percent}%</span>
          </div>
          <Progress value={percent} />
          <p className="text-xs text-muted-foreground">
            {counts.in_progress} in progress · {counts.open} open
          </p>
        </div>
      </div>

      {next.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Next up</CardTitle>
            <CardDescription>In progress first, then the first open tasks in plan order.</CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="divide-y">
              {next.map((t) => (
                <TaskRow key={t.id} task={t} />
              ))}
            </ul>
          </CardContent>
        </Card>
      )}

      <div className="grid gap-4 xl:grid-cols-2">
        {phases.map((phase) => {
          const p = percentOf(phase.counts);
          return (
            <Card key={phase.id} size="sm">
              <CardHeader>
                <CardTitle className="flex items-baseline gap-2">
                  <span className="font-mono">{phase.id}</span>
                  <Markdown inline text={phase.title} className="truncate" />
                  <span className="ml-auto shrink-0 text-xs font-normal text-muted-foreground">
                    {phase.counts.done}/{phase.counts.total}
                  </span>
                </CardTitle>
                <Progress value={p} className="mt-1" aria-label={`${phase.id} ${p}% done`} />
              </CardHeader>
              <CardContent>
                <ul className="divide-y">
                  {phase.tasks.map((t) => (
                    <TaskRow key={t.id} task={t} />
                  ))}
                </ul>
              </CardContent>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
