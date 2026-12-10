"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { benchApi, type BenchMode, type ModelOption, type Session } from "../api";
import { BENCH } from "../dictionary";

const W = BENCH.workbench.newSession;
const FIELD = "h-8 w-full rounded-md border bg-background px-2 text-xs outline-none focus-visible:ring-2 focus-visible:ring-ring/50";

const optionValue = (m: Pick<ModelOption, "provider" | "model">) => `${m.provider}:${m.model}`;

/**
 * « New session » (the pane's menu): a session is one model (ADR-120), chosen here, fixed for its life and named in
 * its pane's header. The model (one the API offers; one that cannot answer now is greyed with why), the mode (each
 * question alone, or the questions in order as one conversation; a recorded conversation's set replays in
 * conversation only), and optionally a name (else the API's: the model's slug and four hex digits) and a description
 * (what this session tests beyond its model: a tool set, a prompt). The session opens in the pane, nothing asked yet:
 * ▶ asks a question, « Launch all » the set.
 */
export function NewSessionDialog({
  open,
  onOpenChange,
  setId,
  conversationOnly,
  onMade,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  setId: string;
  /** The set is a recorded conversation: its replays run in conversation mode only. */
  conversationOnly: boolean;
  onMade: (session: Session) => void;
}) {
  const queryClient = useQueryClient();
  const models = useQuery({ queryKey: ["bench", "models"], queryFn: benchApi.models, enabled: open, staleTime: 30_000 });
  const fallback = models.data?.find((m) => m.default && !m.refused) ?? models.data?.find((m) => !m.refused) ?? null;
  const [picked, setPicked] = useState<string | null>(null);
  const model = models.data?.find((m) => optionValue(m) === picked) ?? fallback;
  const [chosenMode, setMode] = useState<BenchMode>("alone");
  const mode: BenchMode = conversationOnly ? "conversation" : chosenMode;
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const create = useMutation({
    mutationFn: () =>
      benchApi.create({
        set_id: setId,
        provider: (model as ModelOption).provider,
        model: (model as ModelOption).model,
        mode,
        name: name.trim() || null,
        description: description.trim() || null,
        launch: false,
      }),
    onSuccess: (made) => {
      void queryClient.invalidateQueries({ queryKey: ["bench", "sessions"] });
      setName("");
      setDescription("");
      if (made.sessions[0]) onMade(made.sessions[0]);
      onOpenChange(false);
    },
  });
  const blocked = model === null ? W.noModel : model.refused ? W.cannotAnswer(model.refused) : null;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent closeLabel={BENCH.sets.close} className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{W.title}</DialogTitle>
          <DialogDescription>{W.lead}</DialogDescription>
        </DialogHeader>
        <form
          className="space-y-3 text-xs"
          onSubmit={(e) => {
            e.preventDefault();
            if (blocked === null) create.mutate();
          }}
        >
          <label className="block space-y-1">
            <span className="font-medium">{W.model}</span>
            <select
              className={FIELD}
              value={model ? optionValue(model) : ""}
              onChange={(e) => setPicked(e.target.value)}
              disabled={!models.data}
              aria-label={W.model}
            >
              {!models.data && <option value="">{BENCH.common.loading}</option>}
              {models.data?.map((m) => (
                <option key={optionValue(m)} value={optionValue(m)} disabled={Boolean(m.refused)} title={m.refused ?? undefined}>
                  {W.modelOption(m.provider, m.model, Boolean(m.default), m.refused ?? null)}
                </option>
              ))}
            </select>
            <span className="block text-muted-foreground">{W.modelHint}</span>
          </label>
          <fieldset className="space-y-1">
            <legend className="font-medium">{W.mode}</legend>
            {(["alone", "conversation"] as const).map((m) => (
              <label key={m} className="flex items-start gap-2">
                <input
                  type="radio"
                  name="bench-new-mode"
                  className="mt-0.5 accent-foreground"
                  checked={mode === m}
                  disabled={conversationOnly && m === "alone"}
                  onChange={() => setMode(m)}
                />
                <span>
                  {BENCH.common.mode[m]}: {BENCH.common.modeHint[m]}
                </span>
              </label>
            ))}
            {conversationOnly && <p className="text-muted-foreground">{W.conversationOnly}</p>}
          </fieldset>
          <label className="block space-y-1">
            <span className="font-medium">{W.name}</span>
            <input className={`${FIELD} font-mono`} value={name} onChange={(e) => setName(e.target.value)} placeholder={W.namePlaceholder} maxLength={120} />
          </label>
          <label className="block space-y-1">
            <span className="font-medium">{W.description}</span>
            <textarea
              className={`${FIELD} h-16 resize-none py-1.5`}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder={W.descriptionPlaceholder}
              maxLength={500}
            />
          </label>
          {(create.error || blocked) && <p className="text-bad">{create.error?.message ?? blocked}</p>}
          <DialogFooter>
            <Button type="submit" size="sm" disabled={blocked !== null || create.isPending}>
              <Plus aria-hidden /> {W.create}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
