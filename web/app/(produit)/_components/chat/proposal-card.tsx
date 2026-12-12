"use client";

import { useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Ban, Check, Clock, Pencil, RotateCcw, Undo2, X, type LucideIcon } from "lucide-react";
import { useT } from "@/components/locale";
import { ObjectKey } from "@/components/object-key";
import { InfoChip } from "@/components/kit/info-chip";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { ApiError, api } from "@/lib/api";
import type { PreviewView } from "@/lib/assistant";
import {
  MAX_TITLE,
  cleanTitle,
  createAnnex,
  invalidateAfterWrite,
  titleProblem,
  useHistory,
  useProposal,
  useUndo,
  type NeedKind,
  type ProposalView,
} from "@/lib/changes";
import type { CardAnswer } from "@/lib/guided";
import type { Dictionary } from "@/lib/i18n/fr";
import { parseKey } from "@/lib/keys";
import {
  STATEMENT,
  answerOf,
  cardButtons,
  cardRefusal,
  decisionOf,
  needEdit,
  keepInLabel,
  proposalLine,
  proposalValues,
  replacementLine,
  type CardButton,
  type CardPress,
} from "@/lib/proposal-line";
import { factsOfProposal, organiseLine } from "@/lib/organise-lines";
import { cn } from "@/lib/utils";
import { AiBlock, AiChip, AiMark, AiText } from "../ai";
import { ErrorNote } from "../error-note";
import { CHIP } from "../object-chip";
import { PANEL_TRIGGER } from "../feedback-sheet";
import { MovesList } from "./moves-list";
import { KeyedText, useOpenRef } from "./refs";
import { AtEnd, Typed, TypedKeys, TypingWhole, useTypingHold, useWriting, useWritten } from "./typing";

type Words = Dictionary["changes"]["proposal"];

const ICONS: Record<CardButton, LucideIcon> = {
  apply: Check,
  edit: Pencil,
  later: Clock,
  excluded: Ban,
  reread: RotateCcw,
  reject: X,
};

/** What « Modifier » opens: a new request's title, or the need's own words (LN.4). */
type Editing = "title" | "need";

/**
 * A change René proposed (ADR-063, René v2.3, P7): one card for every operation (rename, merge, move, « Pas une
 * demande », priority, a new request, a need taken out of its request). It shows the diff, then its answers
 * (`cardButtons`): Appliquer / Ignorer, Modifier where there is a title to write (a rename, a new request: the PO writes
 * their own), « Plus tard » / « Sans suite » on a need taken out of its request (the PO's choice at the click, ADR-113).
 * In the chat the decision goes to `POST /proposals/{id}/decision`, the only way to resume the proposal's graph.
 *
 * In the guided analysis (`onDecide`, rev 2 layer 4a) the card is a need's: Valider · Modifier · Plus tard · Sans suite
 * · Réanalyser go to the session, which applies them and moves on (the model never applies anything); Modifier opens a
 * new request's title or the need's own words (« Modifier le besoin », LN.4), its placement proposed again after.
 *
 * René's words are violet (a proposed title, a new request's description and needs, with who wrote them); the diff of
 * the other operations is code's (keys, titles as shown, the needs it moves), and so are a priority proposal's moves
 * (`preview`, computed when it was proposed): neutral ink. A card René's own card replaced (« remplacée ») stays, muted.
 */
export function ProposalCard({
  proposalId,
  preview,
  onDecide,
  decidable = true,
  offered,
}: {
  proposalId: number;
  preview?: PreviewView;
  /** The guided analysis's card (P7, TC.37): the PO's answer goes to the session instead of the proposal's own route. */
  onDecide?: (answer: CardAnswer) => Promise<unknown>;
  /** False: the card shows, without its answers (a chat entry the guided session moved past, TC.37). */
  decidable?: boolean;
  /**
   * Another guided loop's answers (rev 2 layer 4b: the backlog's cleanup, `lib/cleanup.ts`): they go to `onDecide`, and
   * the card looks as René's own (Appliquer, Modifier a title), not as the analysis's need card.
   */
  offered?: CardButton[];
}) {
  const t = useT();
  const p = t.changes.proposal;
  const queryClient = useQueryClient();
  const openRef = useOpenRef();
  const proposal = useProposal(proposalId);
  const [editing, setEditing] = useState<Editing | null>(null);
  const guided = onDecide !== undefined && offered === undefined;
  // René writes the card (typing.tsx): its frame at its final size at once, its texts filling in order; the PO decides
  // only once it is whole, so its answers wait, disabled, and focus cannot land on them before.
  const writing = useWriting();
  const written = useWritten();
  const decide = useMutation({
    mutationFn: async (press: CardPress) => {
      if (onDecide) {
        const answer = answerOf(press);
        if (answer) await onDecide(answer); // the session refreshes what its decision touched
        return null;
      }
      const decision = decisionOf(press);
      return decision ? api.decideProposal(proposalId, decision) : null;
    },
    // Refused (409): the card closed meanwhile (« déjà fait par vous », « remplacée »): show it as it stands now.
    onError: () => void queryClient.invalidateQueries({ queryKey: ["proposal", proposalId] }),
    onSuccess: (view: ProposalView | null) => {
      setEditing(null);
      if (view === null) return;
      queryClient.setQueryData(["proposal", proposalId], view);
      // Applied: every screen that shows the touched objects goes stale (the page behind the chat shows the change).
      if (view.status === "applied") void invalidateAfterWrite(queryClient, view.operation);
    },
  });

  if (proposal.isPending) return <CardLoading label={p.loading} guided={guided} />;
  if (proposal.isError) return <ErrorNote error={proposal.error} byStatus={{ 404: p.notFound }} />;
  const view = proposal.data;
  // Answered elsewhere, or closed by an update while René was writing it: its final state, at once.
  if (view.status !== "waiting" && writing) {
    return (
      <TypingWhole>
        <ProposalCard proposalId={proposalId} preview={preview} onDecide={onDecide} decidable={decidable} offered={offered} />
      </TypingWhole>
    );
  }
  const { target } = view;
  const waiting = view.status === "waiting";
  const answerable = waiting && decidable;
  const rename = view.operation === "rename";
  const need = needOf(view);
  // Modifier: a new request's title first (its need's words one tab away, in the guided analysis), a need's words.
  const edits: Editing[] = guided
    ? view.operation === "create"
      ? need
        ? ["title", "need"]
        : ["title"]
      : need
        ? ["need"]
        : []
    : rename || view.operation === "create"
      ? ["title"]
      : [];
  const buttons = (offered ?? cardButtons(view.operation, guided)).filter((b) => b !== "edit" || edits.length > 0);
  // « Ignorer » on a need taken out of its request reads as its result, so it is never taken for « Sans suite »
  const keepIn = keepInLabel(view.operation, view.detail, p.keepIn);
  // A refusal the card says calmly (422: a choice or a need's words not taken); any other error as one.
  const refusal = decide.error instanceof ApiError ? cardRefusal(decide.error.status, decide.error.message) : null;
  const pending = decide.isPending ? decide.variables.button : null;
  // A new request exists once applied: until then its key names nothing to open. A need (BES-n) has no panel yet.
  const exists = (view.operation !== "create" || view.status === "applied") && target.type !== "need";

  return (
    <article className="flex flex-col gap-3 rounded-lg border bg-background p-3 text-sm">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <h3 className={cn("flex flex-wrap items-center gap-2 font-semibold", view.status === "replaced" && "text-muted-foreground")}>
          <span>
            <Typed at="000" text={p.titles[view.operation]} />
          </span>
          {/* The target opens in the side panel, beside René's window (TU.9): the page stays where it is. */}
          {exists ? (
            <button
              type="button"
              onClick={() => target.type !== "need" && openRef({ type: target.type, id: target.id })}
              aria-label={p.open(target.key)}
              aria-haspopup="dialog"
              {...{ [PANEL_TRIGGER]: "" }}
              className="rounded font-mono text-xs font-medium text-muted-foreground underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              <Typed at="001" text={`${p.types[target.type]} ${target.key}`} />
            </button>
          ) : (
            <span className="font-mono text-xs font-medium text-muted-foreground">
              <Typed at="001" text={`${p.types[target.type]} ${target.key}`} />
            </span>
          )}
        </h3>
        <AtEnd>
          <InfoChip>{p.statuses[view.status]}</InfoChip>
        </AtEnd>
      </header>

      {/* « Remplacée »: René's own card for that need, below in the thread, is the one to decide. */}
      <div className={cn(view.status === "replaced" && "opacity-60")}>
        <Diff view={view} preview={preview} t={t} />
      </div>

      {answerable && editing === null && (
        <>
          <AtEnd>
            <InfoChip className="self-start">{p.waiting}</InfoChip>
          </AtEnd>
          <footer className="flex flex-wrap items-center gap-2">
            {buttons.map((button) => {
              const Icon = ICONS[button];
              return (
                <Button
                  key={button}
                  size="sm"
                  variant={variantOf(button, guided)}
                  disabled={decide.isPending || !written}
                  onClick={() => (button === "edit" ? setEditing(edits[0]) : decide.mutate({ button }))}
                >
                  {!(button === "reject" && keepIn) && <Icon aria-hidden />}
                  {button === "reject" && keepIn ? keepIn : labelOf(button, guided, pending === button, p)}
                </Button>
              );
            })}
          </footer>
        </>
      )}
      {answerable && editing !== null && (
        <div className="flex flex-col gap-2">
          {edits.length > 1 && (
            <div role="group" className="flex w-fit gap-0.5 rounded-lg border p-0.5">
              {edits.map((mode) => (
                <Button
                  key={mode}
                  type="button"
                  size="xs"
                  variant={editing === mode ? "secondary" : "ghost"}
                  aria-pressed={editing === mode}
                  onClick={() => setEditing(mode)}
                >
                  {mode === "title" ? p.editTitle : p.editNeed}
                </Button>
              ))}
            </div>
          )}
          {editing === "title" ? (
            <EditForm
              view={view}
              pending={decide.isPending}
              onCancel={() => setEditing(null)}
              onSubmit={(title) => decide.mutate({ button: "edit", title })}
            />
          ) : (
            <NeedForm
              statement={need?.statement ?? ""}
              pending={decide.isPending}
              onCancel={() => setEditing(null)}
              onSubmit={(edit) => decide.mutate({ button: "edit_need", ...edit, ...(need ? { need: need.id } : {}) })}
            />
          )}
        </div>
      )}

      {view.status === "applied" && <Applied view={view} />}
      {view.status === "rejected" && <p className="text-xs text-muted-foreground">{t.chat.organise.ignored}</p>}
      {view.status === "stale" && <p className="text-xs text-warn">{rename ? p.stale : p.staleChange}</p>}
      {view.status === "done" && <p className="text-xs text-muted-foreground">{p.done}</p>}
      {view.status === "replaced" &&
        (view.replaced_by != null ? (
          <ReplacedBy proposalId={view.replaced_by} />
        ) : (
          <p className="text-xs text-muted-foreground">{p.replaced}</p>
        ))}
      {refusal ? (
        <p role="status" className="text-xs text-warn">
          {refusal === "choice" ? t.chat.guided.card.refusedChoice : t.chat.guided.card.refusedNeed}
        </p>
      ) : (
        decide.isError && <ErrorNote error={decide.error} byStatus={{ 409: p.conflict }} />
      )}
    </article>
  );
}

/**
 * The card's frame while its proposal loads, René writing it: a guided placement's own layout (its title, its target,
 * a two-line sentence, a two-line quote, its answers' row, disabled) with every text under the shimmer, so the frame
 * is the written card's size and nothing jumps when the data comes. The entry waits here (`useTypingHold`) until then.
 * Outside a live turn, the plain loading line.
 */
function CardLoading({ label, guided }: { label: string; guided: boolean }) {
  const t = useT();
  const p = t.changes.proposal;
  const writing = useWriting();
  useTypingHold("000", writing);
  if (!writing) return <p className="text-xs text-muted-foreground">{label}</p>;
  return (
    <article aria-busy aria-label={label} className="flex flex-col gap-3 rounded-lg border bg-background p-3 text-sm">
      <header aria-hidden className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex flex-wrap items-center gap-2 font-semibold">
          <span className="typing-rest">{p.titles.place}</span>
          <span className="typing-rest font-mono text-xs font-medium">{FILLER.slice(0, 12)}</span>
        </h3>
        <InfoChip className="invisible">{p.statuses.waiting}</InfoChip>
      </header>
      <div aria-hidden className="flex flex-col gap-1.5">
        <Lines widths={[100, 70]} chip />
        <Lines widths={[100, 55]} mark />
      </div>
      <InfoChip aria-hidden className="invisible self-start">
        {p.waiting}
      </InfoChip>
      <footer className="flex flex-wrap items-center gap-2">
        {cardButtons("place", guided).map((button) => {
          const Icon = ICONS[button];
          return (
            <Button key={button} size="sm" variant={variantOf(button, guided)} disabled>
              <Icon aria-hidden />
              {labelOf(button, guided, false, p)}
            </Button>
          );
        })}
      </footer>
    </article>
  );
}

/** Words of no meaning, hidden under the shimmer: they give a loading card's lines their text's own height. */
const FILLER = "mmmm nnnnnn oooo mmmmmmm nnnn ooooooo mmmmm nnnnnnn oooo mmmmmm nnnnn ooooooo mmmm nnnnnn oooo mmmmmmm nnnn";

/**
 * A paragraph of `widths.length` lines, each one exactly one text line (cut, never wrapped) of that width in %. `chip`:
 * a key chip's box on the first line, as the card's sentence has it (a chip is a little taller than the text); `mark`:
 * René's words, the AI mark first, as the need's quote has it.
 */
function Lines({ widths, chip = false, mark = false }: { widths: number[]; chip?: boolean; mark?: boolean }) {
  return (
    <p className="text-sm">
      {widths.map((w, i) => (
        <span key={i} className="block overflow-hidden whitespace-nowrap" style={{ width: `${w}%` }}>
          {mark && i === 0 && <AiMark className="mr-1 -mt-0.5" />}
          {chip && i === 0 && (
            <>
              <span className="typing-rest">{FILLER.slice(0, 19)}</span>
              <span className={cn(CHIP, "typing-chip mx-0.5 align-baseline font-mono")}>
                <span>{FILLER.slice(0, 6)}</span>
              </span>
            </>
          )}
          <span className="typing-rest">{FILLER}</span>
        </span>
      ))}
    </p>
  );
}

/**
 * The need a card shows, for « Modifier le besoin » (sent with its id, the API's `need`): a placement's, or the one need
 * a new request of the guided analysis would hold.
 */

function needOf(view: ProposalView): { id: number; statement: string } | null {
  if (view.operation === "place" || view.operation === "release") return view.detail.need ?? null;
  const needs = createAnnex(view)?.needs ?? [];
  return needs.length === 1 ? needs[0] : null;
}

/**
 * A card closed « remplacée » names the card that replaced it (René's own, for the same need, below in the thread): what
 * it does, by key. Nothing was applied by this one.
 */
function ReplacedBy({ proposalId }: { proposalId: number }) {
  const t = useT();
  const p = t.changes.proposal;
  const replacement = useProposal(proposalId);
  if (!replacement.data) return <p className="text-xs text-muted-foreground">{p.replaced}</p>;
  const what = replacementLine(replacement.data, p.lines, p.titles);
  return (
    <p className="text-xs text-muted-foreground">
      <KeyedText text={t.chat.guided.card.replacedBy(what)} bare />
    </p>
  );
}

/** Valider first; « Plus tard » leads a « take it out » card; Ignorer stays quiet. */
function variantOf(button: CardButton, guided: boolean): "default" | "outline" | "ghost" {
  if (button === "apply" || (button === "later" && !guided)) return "default";
  return button === "reject" ? "ghost" : "outline";
}

function labelOf(button: CardButton, guided: boolean, pending: boolean, p: Words): string {
  switch (button) {
    case "apply":
      return pending ? p.applying : guided ? p.validate : p.apply;
    case "reread":
      return pending ? p.rereading : p.reread;
    case "later":
    case "excluded":
      return pending ? p.applying : p[button];
    default:
      return p[button];
  }
}

/**
 * What the proposal changes, per operation: a rename's titles (René's in violet); a new request's form; a priority's
 * before → after, and the moves its preview computed; every other operation in one line by key from the API's diff
 * (`proposalLine`: « Ranger le besoin de FB-n dans REQ-m »…), with the value that changes when there is one (a need's
 * sentence or kind, a bug's status) and the PO's note.
 */
function Diff({ view, preview, t }: { view: ProposalView; preview?: PreviewView; t: Dictionary }) {
  const p = t.changes.proposal;
  if (view.operation === "rename") {
    return (
      <dl className="grid grid-cols-[auto_1fr] items-baseline gap-x-3 gap-y-1" lang="fr">
        <dt className="text-xs text-muted-foreground">{p.before}</dt>
        <dd className="text-muted-foreground line-through decoration-muted-foreground/50">
          <Typed at="002.000" text={view.before} />
        </dd>
        <dt className="text-xs text-muted-foreground">{p.after}</dt>
        <dd className="flex items-center gap-1.5">
          <ArrowRight className="size-3.5 shrink-0 text-muted-foreground" aria-hidden />
          <AiText lang="fr">
            <Typed at="002.001" text={view.after} />
          </AiText>
        </dd>
      </dl>
    );
  }
  if (view.operation === "create") return <CreateDiff view={view} t={t} />;
  if (view.operation === "reprioritize") {
    return (
      <div className="flex flex-col gap-2">
        <p className="flex flex-wrap items-center gap-1.5 tabular-nums" lang="fr">
          <span className="text-xs text-muted-foreground">{p.priority}</span>
          <span className="text-muted-foreground">{view.detail.before}</span>
          <ArrowRight className="size-3.5 shrink-0 text-muted-foreground" aria-hidden />
          <span>{view.detail.after}</span>
        </p>
        {preview && <MovesList preview={preview} />}
      </div>
    );
  }
  const line = proposalLine(view.operation, view.detail, p.lines);
  const values = proposalValues(view.operation, view.detail);
  const need = view.operation === "place" || view.operation === "release" ? view.detail.need : null;
  const word = (value: string) => p.values[value] ?? value;
  return (
    <div className="flex flex-col gap-1.5">
      <p className="text-sm" lang="fr">
        {line ? (
          <TypedKeys at="002.000" text={line} bare />
        ) : (
          <Typed at="002.000" text={`${view.detail.before} → ${view.detail.after}`} />
        )}
      </p>
      {/* The need's own words: two needs of one feedback joining one request are two different cards. */}
      {need && (
        <p className="text-sm">
          <AiText lang="fr">
            <Typed at="002.001" text={`« ${need.statement} »`} />
          </AiText>
        </p>
      )}
      {/* A need's sentence or kind, a bug's status, severity or kind: the value before, the one proposed. */}
      {values && (
        <p className="flex flex-wrap items-center gap-1.5 text-sm" lang="fr">
          {values.before && (
            <span className="text-muted-foreground line-through decoration-muted-foreground/50">
              <Typed at="002.002" text={word(values.before)} />
            </span>
          )}
          {values.before && <ArrowRight className="size-3.5 shrink-0 text-muted-foreground" aria-hidden />}
          <span>
            <Typed at="002.003" text={word(values.after)} />
          </span>
        </p>
      )}
      {view.detail.note && (
        <p className="text-xs text-muted-foreground">
          <Typed at="002.004" text={view.detail.note} />
        </p>
      )}
    </div>
  );
}

/**
 * A new request René wrote (P7): its title, its description and the needs it would hold, all his words (violet), with
 * who wrote them (the chip: the step's run, provider and model). The needs' feedback keys open in the side panel.
 */
function CreateDiff({ view, t }: { view: ProposalView; t: Dictionary }) {
  const p = t.changes.proposal;
  const annex = createAnnex(view);
  const openRef = useOpenRef();
  return (
    <div className="flex flex-col gap-2.5" lang="fr">
      <dl className="grid grid-cols-[auto_1fr] items-baseline gap-x-3 gap-y-1.5">
        <dt className="text-xs text-muted-foreground">{p.newTitle}</dt>
        <dd className="flex flex-wrap items-center gap-2">
          <AiText lang="fr" className="font-medium">
            <Typed at="002.000" text={view.detail.subject?.title ?? ""} />
          </AiText>
          {annex && <AiChip by={annex.generated_by} showRun />}
        </dd>
        {annex?.description && (
          <>
            <dt className="text-xs text-muted-foreground">{p.newDescription}</dt>
            <dd>
              <AiBlock className="text-sm">
                <Typed at="002.001" text={annex.description} />
              </AiBlock>
            </dd>
          </>
        )}
      </dl>
      {annex && annex.needs.length > 0 && (
        <section className="flex flex-col gap-1">
          <h4 className="text-xs text-muted-foreground">{p.newNeeds(annex.needs.length)}</h4>
          <ul className="flex flex-col gap-1">
            {annex.needs.map((need, i) => (
              <li key={need.id} className="flex items-baseline gap-2 text-sm">
                <button
                  type="button"
                  onClick={() => {
                    const key = parseKey(need.feedback_key);
                    if (key) openRef(key);
                  }}
                  aria-label={p.open(need.feedback_key)}
                  aria-haspopup="dialog"
                  {...{ [PANEL_TRIGGER]: "" }}
                  className="shrink-0 rounded outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
                >
                  <ObjectKey type="feedback" label={need.feedback_key} className="text-xs" />
                </button>
                <AiText lang="fr">
                  <Typed at={`002.${String(i + 2).padStart(3, "0")}`} text={need.statement} />
                </AiText>
              </li>
            ))}
          </ul>
        </section>
      )}
      {annex?.recovered && <p className="text-xs text-muted-foreground">{p.recovered}</p>}
    </div>
  );
}

function EditForm({
  view,
  pending,
  onCancel,
  onSubmit,
}: {
  view: ProposalView;
  pending: boolean;
  onCancel: () => void;
  onSubmit: (title: string) => void;
}) {
  const t = useT();
  const p = t.changes.proposal;
  // A rename: René's title, checked against the one shown before it; a new request: René's title, checked against
  // itself (the PO's own must differ). As the API checks them.
  const proposed = view.operation === "create" ? (view.detail.subject?.title ?? "") : view.after;
  const titled = view.target.type === "theme" ? "theme" : "request"; // only a rename or a create is edited
  const [text, setText] = useState(proposed);
  const problem = titleProblem(text, titled, view.operation === "create" ? proposed : view.before);
  const note =
    problem === "too_long"
      ? t.changes.problems.too_long(MAX_TITLE[titled])
      : problem === "empty"
        ? t.changes.problems.empty
        : problem === "unchanged"
          ? t.changes.problems.unchanged
          : null;
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (problem === null) onSubmit(cleanTitle(text));
  };
  return (
    <form onSubmit={submit} className="flex flex-col gap-2">
      <label className="flex flex-col gap-1 text-xs text-muted-foreground">
        {p.editLabel}
        <Input
          autoFocus
          lang="fr"
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => e.key === "Escape" && onCancel()}
          aria-invalid={note !== null}
          className="text-foreground"
        />
      </label>
      {note && <p className="text-xs text-warn">{note}</p>}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" size="sm" disabled={problem !== null || pending}>
          <Check aria-hidden />
          {pending ? p.applying : p.confirm}
        </Button>
        <Button type="button" size="sm" variant="ghost" disabled={pending} onClick={onCancel}>
          <X aria-hidden />
          {p.cancel}
        </Button>
      </div>
    </form>
  );
}

/**
 * « Modifier le besoin » (LN.4): the need's own words, and its kind when the PO changes it, before its placement is
 * proposed again. Checked as the API checks a need's sentence; nothing changed sends nothing.
 */
function NeedForm({
  statement,
  pending,
  onCancel,
  onSubmit,
}: {
  statement: string;
  pending: boolean;
  onCancel: () => void;
  onSubmit: (edit: { statement?: string; kind?: NeedKind }) => void;
}) {
  const t = useT();
  const p = t.changes.proposal;
  const [text, setText] = useState(statement);
  const [kind, setKind] = useState<NeedKind | null>(null);
  const edit = needEdit(text, statement, kind);
  const problem = typeof edit === "string" ? edit : null;
  const note =
    problem === "short"
      ? p.needProblems.short(STATEMENT.min)
      : problem === "too_long"
        ? p.needProblems.too_long(STATEMENT.max)
        : problem === "unchanged" && text !== statement
          ? p.needProblems.unchanged
          : null;
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (typeof edit !== "string") onSubmit(edit);
  };
  const kinds: (NeedKind | null)[] = [null, "feature", "bug"];
  return (
    <form onSubmit={submit} className="flex flex-col gap-2">
      <label className="flex flex-col gap-1 text-xs text-muted-foreground">
        {p.needLabel}
        {/* One sentence, wrapped as it reads: Enter sends it, Escape leaves it. */}
        <Textarea
          autoFocus
          lang="fr"
          rows={2}
          value={text}
          maxLength={STATEMENT.max + 50}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Escape") onCancel();
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              e.currentTarget.form?.requestSubmit();
            }
          }}
          aria-invalid={note !== null}
          className="min-h-0 text-foreground"
        />
      </label>
      <div role="radiogroup" aria-label={p.kindLabel} className="flex flex-wrap items-center gap-1 text-xs text-muted-foreground">
        <span className="mr-1">{p.kindLabel}</span>
        {kinds.map((value) => (
          <Button
            key={value ?? "same"}
            type="button"
            size="xs"
            role="radio"
            aria-checked={kind === value}
            variant={kind === value ? "secondary" : "ghost"}
            onClick={() => setKind(value)}
          >
            {value === null ? p.kindSame : p.values[value]}
          </Button>
        ))}
      </div>
      {note && <p className="text-xs text-warn">{note}</p>}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" size="sm" disabled={problem !== null || pending}>
          <Check aria-hidden />
          {pending ? p.applying : p.confirm}
        </Button>
        <Button type="button" size="sm" variant="ghost" disabled={pending} onClick={onCancel}>
          <X aria-hidden />
          {p.cancel}
        </Button>
      </div>
    </form>
  );
}

/**
 * What was applied and, while the change can still be undone, its « Annuler » (via the chat). A rename says the title
 * applied; a need taken out of its request, where it went (the PO's choice, §3.10 H); the other operations say
 * « Appliquée » (the card above still shows what they did).
 */
function Applied({ view }: { view: ProposalView }) {
  const t = useT();
  const p = t.changes.proposal;
  const history = useHistory(view.target.key);
  const undo = useUndo("chat");
  const entry = history.data?.find((e) => e.id === view.entry_id);
  const rename = view.operation === "rename";
  const { choice, need, source } = view.detail;
  // The « C'est fait » line of the conversation map (§4.1 C, §2.2 D; rev 2 layer 4b), as a page's change says it.
  const done = organiseLine(factsOfProposal(view), t.chat.organise);
  const said =
    view.operation === "release" && choice && need && source
      ? p.released[choice](need.statement, source.key)
      : (done ?? (rename ? p.applied(view.applied ?? "") : p.appliedChange));
  return (
    <div className="flex flex-col gap-2">
      <p className="flex flex-wrap items-center gap-2 text-xs text-ok">
        <span lang="fr">
          <Typed at="003" text={said} />
        </span>
        {entry?.undo.possible && (
          <Button size="xs" variant="outline" className="ml-auto" disabled={undo.isPending} onClick={() => undo.mutate(entry.id)}>
            <Undo2 aria-hidden />
            {rename ? p.undo : p.undoChange}
          </Button>
        )}
      </p>
      {entry?.undone_by != null && <p className="text-xs text-muted-foreground">{rename ? p.undone : p.undoneChange}</p>}
      {undo.isError && <ErrorNote error={undo.error} byStatus={{ 409: t.changes.history.undoConflict }} tone="warn" />}
    </div>
  );
}
