"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { api } from "../_lib/api";

const REPLAY = [
  { on: false, label: "Live models" },
  { on: true, label: "Replay" },
] as const;

/**
 * The replay switch (`PUT /llm/replay`): the demo fallback, over every graph and the chat; a run already started keeps
 * its model. One switch in the console, on Settings → Models (it was on Architecture); Réglages has the PO's twin.
 */
export function ReplaySwitch({ replay }: { replay: boolean }) {
  const queryClient = useQueryClient();
  const mutation = useMutation({
    mutationFn: api.setReplay,
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: ["overview"] });
      void queryClient.invalidateQueries({ queryKey: ["health", "llm"] });
      void queryClient.invalidateQueries({ queryKey: ["console", "models"] });
    },
  });
  return (
    <div className="flex flex-col items-start gap-1">
      <div className="flex items-center gap-1 rounded-lg border bg-background p-1" role="group" aria-label="Replay">
        {REPLAY.map((p) => (
          <Button
            key={p.label}
            size="sm"
            variant={replay === p.on ? "default" : "ghost"}
            disabled={mutation.isPending}
            onClick={() => mutation.mutate(p.on)}
          >
            {p.label}
          </Button>
        ))}
      </div>
      {mutation.error && <p className="max-w-md text-xs text-bad">{mutation.error.message}</p>}
    </div>
  );
}
