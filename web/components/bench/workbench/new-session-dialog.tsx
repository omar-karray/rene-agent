"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { LoaderCircle, Plus } from "lucide-react";
import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { NAME_CHARS, namePreview } from "@/lib/bench-sessions";
import { SLOTS, type Slot } from "@/lib/bench-workbench";
import { benchApi, type BenchMode, type ModelOption, type Session } from "../api";
import { BENCH } from "../dictionary";

const W = BENCH.workbench.newSession;
const MODES: readonly BenchMode[] = ["alone", "conversation"];

const optionValue = (m: Pick<ModelOption, "provider" | "model">) => `${m.provider}:${m.model}`;

/**
 * « New session » (the Sessions card, an empty chat): a session is one model (ADR-120), chosen here, fixed for its
 * life. The model (one the API offers; one that cannot answer now is greyed with why), the mode (each question alone,
 * or the questions in order as one conversation; a recorded conversation's set replays in conversation only), the chat
 * it opens in, and optionally a name and a description (what it tests beyond its model: a tool set, a prompt). The
 * name it will get is previewed as the PO types: theirs in the bench's form, else the model's slug and four hex digits
 * the API draws. Nothing is asked yet: « Launch all » in its row, or ▶ on a question.
 */
export function NewSessionDialog({
  open,
  onOpenChange,
  setId,
  conversationOnly,
  chat,
  inChats,
  onMade,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  setId: string;
  /** The set is a recorded conversation: its replays run in conversation mode only. */
  conversationOnly: boolean;
  /** The chat it opens in, unless the PO picks the other. */
  chat: Slot;
  /** The session each chat shows: the one it replaces is said. A new session is in no chat yet, so it never shows in
   * both (one session, one chat). */
  inChats: Record<Slot, number | null>;
  onMade: (session: Session, chat: Slot) => void;
}) {
  const queryClient = useQueryClient();
  const ids = { model: useId(), name: useId(), description: useId() };
  const models = useQuery({ queryKey: ["bench", "models"], queryFn: benchApi.models, enabled: open, staleTime: 30_000 });
  const fallback = models.data?.find((m) => m.default && !m.refused) ?? models.data?.find((m) => !m.refused) ?? null;
  const [picked, setPicked] = useState<string | null>(null);
  const model = models.data?.find((m) => optionValue(m) === picked) ?? fallback;
  const [chosenMode, setMode] = useState<BenchMode>("alone");
  const mode: BenchMode = conversationOnly ? "conversation" : chosenMode;
  const [into, setInto] = useState<Slot>(chat);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const preview = namePreview(model?.model ?? null, name);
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
      if (made.sessions[0]) onMade(made.sessions[0], into);
      onOpenChange(false);
    },
  });
  // Why it cannot be made now; null while the models load (the button waits) or when it can.
  const blocked =
    model === null
      ? models.data
        ? W.noModel
        : null
      : model.refused
        ? W.cannotAnswer(model.refused)
        : preview.tooLong
          ? W.tooLong(NAME_CHARS)
          : null;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent closeLabel={BENCH.sets.close} className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{W.title}</DialogTitle>
          <DialogDescription>{W.lead}</DialogDescription>
        </DialogHeader>
        <form
          className="space-y-4 text-sm"
          onSubmit={(e) => {
            e.preventDefault();
            if (blocked === null && model !== null) create.mutate();
          }}
        >
          <div className="space-y-1.5">
            <label htmlFor={ids.model} className="text-xs font-medium">
              {W.model}
            </label>
            <Select value={model ? optionValue(model) : undefined} onValueChange={setPicked} disabled={!models.data}>
              <SelectTrigger id={ids.model} className="w-full font-mono text-xs">
                <SelectValue placeholder={models.error ? W.modelsFailed : BENCH.common.loading} />
              </SelectTrigger>
              <SelectContent>
                {models.data?.map((m) => (
                  <SelectItem key={optionValue(m)} value={optionValue(m)} disabled={Boolean(m.refused)} title={m.refused ?? undefined} className="font-mono text-xs">
                    {W.modelOption(m.provider, m.model, Boolean(m.default), m.refused ?? null)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <p className="text-xs text-muted-foreground">{W.modelHint}</p>
            {models.error && (
              <p className="flex items-center gap-2 text-xs text-bad">
                {models.error.message}
                <Button type="button" size="xs" variant="outline" onClick={() => void models.refetch()}>
                  {W.retry}
                </Button>
              </p>
            )}
          </div>

          <fieldset className="space-y-1.5">
            <legend className="mb-1.5 text-xs font-medium">{W.mode}</legend>
            <RadioGroup value={mode} onValueChange={(v) => setMode(v === "conversation" ? "conversation" : "alone")} className="gap-2">
              {MODES.map((m) => (
                <label key={m} className="flex items-start gap-2 text-xs">
                  <RadioGroupItem value={m} disabled={conversationOnly && m === "alone"} className="mt-0.5" />
                  <span>
                    <span className="font-medium">{BENCH.common.mode[m]}</span>
                    <span className="text-muted-foreground"> · {BENCH.common.modeHint[m]}</span>
                  </span>
                </label>
              ))}
            </RadioGroup>
            {conversationOnly && <p className="text-xs text-muted-foreground">{W.conversationOnly}</p>}
          </fieldset>

          <fieldset className="space-y-1.5">
            <legend className="mb-1.5 text-xs font-medium">{W.openIn}</legend>
            <RadioGroup value={into} onValueChange={(v) => setInto(SLOTS.find((slot) => slot === v) ?? "a")} className="flex flex-wrap gap-x-4 gap-y-1">
              {SLOTS.map((slot) => (
                <label key={slot} className="flex items-center gap-2 text-xs">
                  <RadioGroupItem value={slot} />
                  {W.chat(slot)}
                </label>
              ))}
            </RadioGroup>
            {inChats[into] !== null && <p className="text-xs text-muted-foreground">{W.replaces(into)}</p>}
          </fieldset>

          <div className="space-y-1.5">
            <label htmlFor={ids.name} className="text-xs font-medium">
              {W.name}
            </label>
            <Input
              id={ids.name}
              className="font-mono text-xs md:text-xs"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder={W.namePlaceholder}
              maxLength={NAME_CHARS * 2}
              aria-invalid={preview.tooLong}
              aria-describedby={`${ids.name}-preview`}
            />
            <p id={`${ids.name}-preview`} className="text-xs text-muted-foreground">
              {preview.generated ? W.generatedAs : W.savedAs} <span className="font-mono text-foreground">{preview.name}</span>
            </p>
          </div>

          <div className="space-y-1.5">
            <label htmlFor={ids.description} className="text-xs font-medium">
              {W.description}
            </label>
            <Textarea
              id={ids.description}
              className="min-h-16 text-xs md:text-xs"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder={W.descriptionPlaceholder}
              maxLength={500}
            />
          </div>

          {(create.error || blocked) && (
            <p className="text-xs text-bad" role="alert">
              {create.error?.message ?? blocked}
            </p>
          )}
          <DialogFooter>
            <Button type="button" size="sm" variant="ghost" onClick={() => onOpenChange(false)}>
              {W.cancel}
            </Button>
            <Button type="submit" size="sm" disabled={blocked !== null || model === null || create.isPending}>
              {create.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <Plus aria-hidden />} {W.create}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
