import { cn } from "@/lib/utils";
import type { Status } from "../_lib/api";

const DOT: Record<Status, string> = {
  ok: "bg-ok-dot",
  degraded: "bg-warn-dot",
  down: "bg-bad-dot",
  planned: "bg-dot-off",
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
    <p className="rounded-md border border-bad-line bg-bad-subtle px-3 py-2 text-sm text-bad">
      Could not load: {error.message}
    </p>
  );
}
