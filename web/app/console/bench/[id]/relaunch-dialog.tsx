"use client";

/**
 * The « Select… » dialog of a session (TC.34): its form (`components/bench/session/relaunch-form.tsx`) fed with the
 * API's selection (the presets now, what the typed words resolve to, or why they name nothing). « Ask again » sends
 * the relaunch; into a new session, the page moves there.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ListFilter } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { actionTitle } from "@/lib/account";
import { benchApi, type Relaunch, type Session } from "@/components/bench/api";
import { BENCH } from "@/components/bench/dictionary";
import { RelaunchForm } from "@/components/bench/session/relaunch-form";
import { READ_ONLY_HOVER } from "../../_components/can-act";

const W = BENCH.session;

export function RelaunchDialog({ session, canAct }: { session: Session; canAct: boolean }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [words, setWords] = useState<{ only: string; layer: string | null }>({ only: "not_pass", layer: null });
  const selection = useQuery({
    queryKey: ["bench", "selection", session.id, words.only, words.layer],
    queryFn: () => benchApi.selection(session.id, words.only, words.layer ?? undefined),
    enabled: open,
    retry: false,
  });
  // The presets stay drawn while a preview is refused: the last selection that resolved.
  const presets = useQuery({
    queryKey: ["bench", "selection", session.id],
    queryFn: () => benchApi.selection(session.id),
    enabled: open,
  });
  const relaunch = useMutation({
    mutationFn: (body: Relaunch) => benchApi.relaunch(session.id, body),
    onSuccess: (made) => {
      setOpen(false);
      void queryClient.invalidateQueries({ queryKey: ["bench"] });
      if (made.session.id !== session.id) router.push(`/console/bench/${made.session.id}`);
    },
  });
  const shown = selection.data ?? (presets.data ? { ...presets.data, resolved: null } : undefined);
  const error = relaunch.error?.message ?? selection.error?.message ?? null;
  const recorded = session.recorded ? W.relaunch.recorded : null;
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button size="sm" variant="outline" disabled={!canAct} title={actionTitle(canAct, W.actions.selectHint)} className={READ_ONLY_HOVER}>
          <ListFilter aria-hidden /> {W.actions.select}
        </Button>
      </DialogTrigger>
      <DialogContent closeLabel={W.panel.close} className="sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>{W.relaunch.title}</DialogTitle>
          <DialogDescription>{recorded ?? W.relaunch.description}</DialogDescription>
        </DialogHeader>
        <RelaunchForm
          mode={session.mode}
          selection={shown}
          error={error}
          canAct={canAct}
          sending={relaunch.isPending}
          onPreview={(only, layer) => setWords({ only, layer })}
          onSubmit={(body) => relaunch.mutate(session.recorded ? { ...body, new_session: true } : body)}
        />
      </DialogContent>
    </Dialog>
  );
}
