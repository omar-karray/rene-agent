import { cn } from "@/lib/utils";
import type { Status } from "../_lib/api";

const DOT: Record<Status, string> = {
  ok: "bg-emerald-500",
  degraded: "bg-amber-500",
  down: "bg-red-500",
  planned: "bg-zinc-300",
};

export function StatusDot({ status, className }: { status: Status; className?: string }) {
  return (
    <span
      className={cn("inline-block size-2.5 shrink-0 rounded-full", DOT[status], className)}
      aria-label={status}
      title={status}
    />
  );
}

export function QueryError({ error }: { error: Error }) {
  return (
    <p className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
      Could not load: {error.message}
    </p>
  );
}
