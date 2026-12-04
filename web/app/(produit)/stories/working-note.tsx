"use client";

import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { useLocale, useT } from "@/components/locale";
import { formatDuration } from "@/lib/i18n/locale";
import { Num } from "../_components/text";

/**
 * What a synchronous story run is doing while the PO waits (`POST /stories/draft`, `regenerate`): about a minute,
 * 3 to 7 model calls, with no trace to follow until it answers. So the note names the chain of steps the server runs
 * (drafting, INVEST critique, revision if needed, estimate) without pretending to know which one is current, and an
 * elapsed timer that ticks every second: the screen never looks frozen.
 */
export function WorkingNote({ kind }: { kind: "draft" | "regenerate" }) {
  const locale = useLocale();
  const p = useT().stories.progress;
  const seconds = useElapsed();
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex flex-col gap-1.5 rounded-md border border-info-line bg-info-subtle px-3 py-2 text-sm text-info"
    >
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <Loader2 className="size-4 animate-spin" aria-hidden />
        <span className="font-medium">{p[kind]}</span>
        {/* Not announced every second: the live region says what runs, the timer is for the eyes. */}
        <span aria-hidden>
          <Num className="text-xs">{p.elapsed(formatDuration(Math.max(seconds, 1), locale))}</Num>
        </span>
      </div>
      <p className="text-xs">{p.steps.join(" · ")}</p>
      <p className="text-xs opacity-80">{p.note}</p>
    </div>
  );
}

/** Whole seconds since the component mounted, ticking every second. */
function useElapsed(): number {
  const [started] = useState(() => Date.now());
  const [now, setNow] = useState(started);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  return Math.floor((now - started) / 1000);
}
