"use client";

import { useState, type FormEvent, type KeyboardEvent, type ReactNode } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Ban, Clock, RotateCcw, type LucideIcon } from "lucide-react";
import { useT } from "@/components/locale";
import { ObjectKey } from "@/components/object-key";
import { ActionRow, type ActionTone, type CardAction } from "@/components/kit/card/action-row";
import { CardFrame } from "@/components/kit/card/card-frame";
import { Note } from "@/components/kit/card/note";
import { VoiceRule } from "@/components/kit/card/voice-rule";
import { InfoChip } from "@/components/kit/info-chip";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { ApiError, api } from "@/lib/api";
import { rememberProposal } from "@/lib/live-store";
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
  cardLayout,
  cardRefusal,
  decisionOf,
  needEdit,
  keepInLabel,
  proposalLine,
  proposalValues,
  replacementLine,
  type CardButton,
  type CardPress,
  type MenuButton,
} from "@/lib/proposal-line";
import { factsOfProposal, organiseLine } from "@/lib/organise-lines";
import { cn } from "@/lib/utils";
import { AiBlock, AiChip, AiMark, AiText } from "../ai";
import { ErrorNote } from "../error-note";
import { CHIP } from "../object-chip";
import { PANEL_TRIGGER } from "../feedback-sheet";
import { CHAT_CARD_LOOKS, type ChatCardKind } from "./card-look";
import { MovesList } from "./moves-list";
import { KeyedText, useOpenRef } from "./refs";
import { AtEnd, Typed, TypedKeys, TypingWhole, useTypingHold, useWriting, useWritten } from "./typing";

type Words = Dictionary["changes"]["proposal"];
type CardWords = Dictionary["chat"]["cards"];

/** The menu's icons: the answers themselves carry none (the owner's pick, 2026-12-11). */
const ICONS: Record<MenuButton, LucideIcon> = {
  later: Clock,
  excluded: Ban,
  reread: RotateCcw,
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
 * new request's title or the need's own words (« Modifier le besoin », LN.4) in place of the need's quote, its
 * placement proposed again after.
 *
 * The card is the kit's (components/kit/card/, the owner's picks of 2026-12-11): its look per kind (`CHAT_CARD_LOOKS`),
 * its head on a band, the note « Rien ne change sans votre décision », three answers at most at the XS size with no icons
 * (Valider, the only high-contrast one; the « not like this » answers behind « Autres choix », each with its line,
 * `cardLayout`). `steps`: the guided step bar, in the card's footer band when its look has one, else just below it.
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
  steps,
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
  /** The guided step bar (kit `StepBar`): where the session stands and its own controls, at the card's bottom. */
  steps?: ReactNode;
}) {
  const t = useT();
  const p = t.changes.proposal;
  const queryClient = useQueryClient();
  const openRef = useOpenRef();
  const proposal = useProposal(proposalId);
  const [editing, setEditing] = useState<Editing | null>(null);
  const guided = onDecide !== undefined && offered === undefined;
  const kind: ChatCardKind = guided ? "guided" : "proposal";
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
      // Applied: the change goes into the live memory, then every screen that shows the touched objects goes stale
      // (the page behind the chat plays it: René's words rewritten as he writes them, the PO's edit at once).
      if (view.status === "applied") {
        rememberProposal(view);
        void invalidateAfterWrite(queryClient, view.operation);
      }
    },
  });

  if (proposal.isPending) return <CardLoading label={p.loading} kind={kind} steps={steps} />;
  if (proposal.isError) return <ErrorNote error={proposal.error} byStatus={{ 404: p.notFound }} />;
  const view = proposal.data;
  // Answered elsewhere, or closed by an update while René was writing it: its final state, at once.
  if (view.status !== "waiting" && writing) {
    return (
      <TypingWhole>
        <ProposalCard
          proposalId={proposalId}
          preview={preview}
          onDecide={onDecide}
          decidable={decidable}
          offered={offered}
          steps={steps}
        />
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
  const open = answerable && editing !== null;
  // A chat card the PO decided closes in place to its compact state (René logic 1, the owner's pick of 2026-12-12): its
  // head, the outcome and « Annuler »; what was done is René's line in the thread at the time of the click
  // (`DecisionLine`). A guided step's card keeps its « C'est fait » line under it (the conversation map's §4.1 C).
  const chat = onDecide === undefined;
  const compact = chat && (view.status === "applied" || view.status === "rejected");
  const done = !chat && view.status === "applied" ? doneLine(view, t) : null;

  return (
    <Framed
      kind={kind}
      steps={steps}
      after={
        done && (
          <VoiceRule className="text-sm leading-relaxed">
            <p lang="fr">
              <TypedKeys at="004" text={done} />
            </p>
          </VoiceRule>
        )
      }
      head={
        <>
          <h3 className={cn("flex min-w-0 flex-wrap items-baseline gap-x-2 font-semibold", view.status === "replaced" && "text-muted-foreground")}>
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
        </>
      }
    >
      {/* « Remplacée »: René's own card for that need, below in the thread, is the one to decide. A rename's title
          form holds its « Avant » itself; the need's form takes the quote's place. */}
      {!compact && !(open && editing === "title" && rename) && (
        <div className={cn(view.status === "replaced" && "opacity-60")}>
          <Diff view={view} preview={preview} t={t} withQuote={!(open && editing === "need")} />
        </div>
      )}

      {answerable && editing === null && (
        <>
          <AtEnd>
            <Note>{p.waiting}</Note>
          </AtEnd>
          <Answers
            buttons={buttons}
            guided={guided}
            keepIn={keepIn}
            pending={pending}
            disabled={decide.isPending || !written}
            onPress={(button) => (button === "edit" ? setEditing(edits[0]) : decide.mutate({ button }))}
          />
        </>
      )}
      {open && (
        <div className="flex flex-col gap-2">
          {edits.length > 1 && (
            <Segmented
              label={p.edit}
              value={editing}
              options={edits.map((mode) => ({ value: mode, label: mode === "title" ? p.editTitle : p.editNeed }))}
              onChange={setEditing}
            />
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
              refused={refusal === "need" ? t.chat.guided.card.refusedNeed : null}
              onCancel={() => setEditing(null)}
              onSubmit={(edit) => decide.mutate({ button: "edit_need", ...edit, ...(need ? { need: need.id } : {}) })}
            />
          )}
        </div>
      )}

      {view.status === "applied" && <Applied view={view} compact={compact} />}
      {view.status === "rejected" && !chat && <p className="text-xs text-muted-foreground">{t.chat.organise.ignored}</p>}
      {view.status === "stale" && <p className="text-xs text-warn">{rename ? p.stale : p.staleChange}</p>}
      {view.status === "done" && <p className="text-xs text-muted-foreground">{p.done}</p>}
      {view.status === "replaced" &&
        (view.replaced_by != null ? (
          <ReplacedBy proposalId={view.replaced_by} />
        ) : (
          <p className="text-xs text-muted-foreground">{p.replaced}</p>
        ))}
      {refusal === "choice" ? (
        <p role="status" className="text-xs text-warn">
          {t.chat.guided.card.refusedChoice}
        </p>
      ) : (
        refusal === null && decide.isError && <ErrorNote error={decide.error} byStatus={{ 409: p.conflict }} />
      )}
    </Framed>
  );
}

/**
 * The kit's card in this kind's look (`CHAT_CARD_LOOKS`), with the step bar in its footer band when the look has one,
 * else just below the card; then `after`, René's line on what the card did.
 */
function Framed({
  kind,
  head,
  steps,
  after,
  children,
  ...props
}: {
  kind: ChatCardKind;
  head: ReactNode;
  steps?: ReactNode;
  after?: ReactNode;
  children: ReactNode;
  "aria-busy"?: boolean;
  "aria-label"?: string;
}) {
  const { look, footer } = CHAT_CARD_LOOKS[kind];
  const card = (
    <CardFrame look={look} head={head} footer={footer ? steps : undefined} {...props}>
      {children}
    </CardFrame>
  );
  const below = footer ? null : steps;
  if (below == null && !after) return card;
  return (
    <div className="flex flex-col gap-2">
      {card}
      {below}
      {after}
    </div>
  );
}

/**
 * The card's answers (`cardLayout`): three at most, the kit's XS, no icons. Valider leads; the « not like this » answers
 * go behind « Autres choix », each with what it does. While one is on its way, its label says so (« Application… »),
 * on the menu's button when it came from the menu.
 */
function Answers({
  buttons,
  guided,
  keepIn,
  pending,
  disabled,
  onPress,
}: {
  buttons: CardButton[];
  guided: boolean;
  keepIn: string | null;
  pending: CardPress["button"] | null;
  disabled: boolean;
  onPress: (button: CardButton) => void;
}) {
  const t = useT();
  const p = t.changes.proposal;
  const c: CardWords = t.chat.cards;
  const { visible, menu } = cardLayout(buttons);
  const actions: CardAction[] = visible.map((button) => ({
    id: button,
    label: button === "reject" && keepIn ? keepIn : labelOf(button, guided, pending === button, p),
    tone: toneOf(button, guided),
    onSelect: () => onPress(button),
  }));
  const fromMenu = menu.find((button) => button === pending);
  return (
    <ActionRow
      actions={actions}
      disabled={disabled}
      menu={{
        label: fromMenu ? labelOf(fromMenu, guided, true, p) : c.more,
        items: menu.map((button) => ({
          id: button,
          label: labelOf(button, guided, false, p),
          description: c.hints[button],
          icon: ICONS[button],
          onSelect: () => onPress(button),
        })),
      }}
    />
  );
}

/**
 * The card's frame while its proposal loads, René writing it: a guided placement's own layout (its title, its target,
 * a two-line sentence, a two-line quote, the note, its answers' row, disabled) with every text under the shimmer, so the
 * frame is the written card's size and nothing jumps when the data comes. The entry waits here (`useTypingHold`) until
 * then. Outside a live turn, the plain loading line.
 */
function CardLoading({ label, kind, steps }: { label: string; kind: ChatCardKind; steps?: ReactNode }) {
  const t = useT();
  const p = t.changes.proposal;
  const writing = useWriting();
  useTypingHold("000", writing);
  if (!writing) return <p className="text-xs text-muted-foreground">{label}</p>;
  const guided = kind === "guided";
  return (
    <Framed
      kind={kind}
      steps={steps}
      aria-busy
      aria-label={label}
      head={
        <>
          <h3 aria-hidden className="flex min-w-0 flex-wrap items-baseline gap-x-2 font-semibold">
            <span className="typing-rest">{p.titles.place}</span>
            <span className="typing-rest font-mono text-xs font-medium">{FILLER.slice(0, 12)}</span>
          </h3>
          <InfoChip aria-hidden className="invisible">
            {p.statuses.waiting}
          </InfoChip>
        </>
      }
    >
      <div aria-hidden className="flex flex-col gap-1.5">
        <Lines widths={[100, 70]} chip />
        <Lines widths={[100, 55]} mark />
      </div>
      <div aria-hidden className="invisible">
        <Note>{p.waiting}</Note>
      </div>
      <Answers buttons={cardButtons("place", guided)} guided={guided} keepIn={null} pending={null} disabled onPress={() => {}} />
    </Framed>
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

/** Valider first (the only high-contrast answer); « Plus tard » leads a « take it out » card; Ignorer stays quiet. */
function toneOf(button: CardButton, guided: boolean): ActionTone {
  if (button === "apply" || (button === "later" && !guided)) return "primary";
  return button === "reject" ? "quiet" : "secondary";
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
function Diff({
  view,
  preview,
  t,
  withQuote = true,
}: {
  view: ProposalView;
  preview?: PreviewView;
  t: Dictionary;
  /** False while « Modifier » opens the need's own words in the quote's place (E1). */
  withQuote?: boolean;
}) {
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
          <AiText lang="fr" className="text-ai">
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
      {need && withQuote && (
        <p className="text-sm">
          <AiText lang="fr" className="text-ai">
            <Typed at="002.001" text={need.statement} />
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
          <span className="text-ai">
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
                <AiText lang="fr" className="text-ai">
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

/**
 * « Modifier » on a title (a rename, a new request; E1, the owner's pick of 2026-12-11): one line, the title shown now
 * struck above it for context (a rename's « Avant »), its helper line and its keys. Checked as the API checks a title.
 */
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
  const max = MAX_TITLE[titled];
  const [text, setText] = useState(proposed);
  const [touched, setTouched] = useState(false);
  const problem = titleProblem(text, titled, view.operation === "create" ? proposed : view.before);
  const length = cleanTitle(text).length;
  const note =
    problem === "too_long"
      ? t.changes.problems.too_long(max)
      : problem === "unchanged" && touched
        ? t.changes.problems.unchanged
        : null;
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (problem === null) onSubmit(cleanTitle(text));
  };
  return (
    <form onSubmit={submit} className="flex flex-col gap-1.5" lang="fr">
      {view.operation === "rename" && (
        <p className="flex items-baseline gap-3 text-sm">
          <span className="text-xs text-muted-foreground">{p.before}</span>
          <span className="min-w-0 text-muted-foreground line-through decoration-muted-foreground/50">{view.before}</span>
        </p>
      )}
      <label className="flex flex-col gap-1">
        <span className={FIELD_LABEL}>{p.editLabel}</span>
        <Input
          autoFocus
          lang="fr"
          value={text}
          disabled={pending}
          onChange={(e) => {
            setText(e.target.value);
            setTouched(true);
          }}
          onKeyDown={(e) => e.key === "Escape" && onCancel()}
          aria-invalid={touched && problem === "too_long"}
          className={cn(FIELD, "h-8")}
        />
      </label>
      <FieldHelp problem={note} empty={length === 0} min={1} max={max} length={length} />
      <FormButtons pending={pending} disabled={problem !== null} onCancel={onCancel} />
    </form>
  );
}

/**
 * « Modifier le besoin » (LN.4; E1, the owner's pick of 2026-12-11), in place of the need's quote: its label, the need's
 * words in a field that grows (two lines, six, then it scrolls), its helper line (the problem left, the count right, a
 * fixed height so nothing moves), its kind as a segmented control, then Valider / Annuler with their keys. Checked as the
 * API checks a need's sentence; nothing changed sends nothing. The field is not marked before the PO types in it; a
 * refusal (422 `need:`) says so above the buttons, the field kept.
 */
function NeedForm({
  statement,
  pending,
  refused,
  onCancel,
  onSubmit,
}: {
  statement: string;
  pending: boolean;
  refused: string | null;
  onCancel: () => void;
  onSubmit: (edit: { statement?: string; kind?: NeedKind }) => void;
}) {
  const t = useT();
  const p = t.changes.proposal;
  const [text, setText] = useState(statement);
  const [touched, setTouched] = useState(false);
  const [kind, setKind] = useState<NeedKind | null>(null);
  const edit = needEdit(text, statement, kind);
  const problem = typeof edit === "string" ? edit : null;
  const length = cleanTitle(text).length;
  const invalid = touched && length > 0 && (problem === "short" || problem === "too_long");
  const note =
    !touched || length === 0
      ? null
      : problem === "short"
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
  // One sentence, wrapped as it reads: Enter (or ⌘/Ctrl+Enter) sends it, Shift+Enter starts a line, Escape leaves it.
  const keys = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Escape") onCancel();
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      e.currentTarget.form?.requestSubmit();
    }
  };
  const kinds: (NeedKind | null)[] = [null, "feature", "bug"];
  return (
    <form onSubmit={submit} className="flex flex-col gap-1.5">
      <label className="flex flex-col gap-1">
        <span className={FIELD_LABEL}>{p.needLabel}</span>
        <Textarea
          autoFocus
          lang="fr"
          rows={2}
          value={text}
          disabled={pending}
          maxLength={STATEMENT.max + 50}
          onChange={(e) => {
            setText(e.target.value);
            setTouched(true);
          }}
          onKeyDown={keys}
          aria-invalid={invalid}
          className={cn(FIELD, "max-h-40 min-h-[60px] resize-none")}
        />
      </label>
      <FieldHelp problem={note} empty={length === 0} min={STATEMENT.min} max={STATEMENT.max} length={length} />
      <Segmented
        label={p.kindLabel}
        value={kind}
        options={kinds.map((value) => ({ value, label: value === null ? p.kindSame : p.values[value] }))}
        onChange={setKind}
        shown
      />
      {refused && (
        <p role="status" className="text-xs text-warn">
          {refused}
        </p>
      )}
      <FormButtons pending={pending} disabled={problem !== null} onCancel={onCancel} />
    </form>
  );
}

/** The form's field label: Caption 11/16, muted. */
const FIELD_LABEL = "text-[11px] leading-4 text-muted-foreground";
/** The form's field: the PO's words in the foreground, a calm focus ring, the warn border once too short or too long. */
const FIELD =
  "rounded-lg px-2.5 py-2 text-sm text-foreground focus-visible:ring-2 focus-visible:ring-ring/25 aria-invalid:border-bad/50 aria-invalid:ring-bad/15 dark:aria-invalid:border-bad/50 dark:aria-invalid:ring-bad/15";

/**
 * Under a field, always there (h-4) so nothing moves: the problem on the left (warn), or the bounds while the field is
 * empty (muted); the count on the right (mono 11, warn past the bound).
 */
function FieldHelp({
  problem,
  empty,
  min,
  max,
  length,
}: {
  problem: string | null;
  empty: boolean;
  min: number;
  max: number;
  length: number;
}) {
  const c = useT().chat.cards;
  return (
    <p className="flex h-4 items-center justify-between gap-2 text-xs leading-4">
      <span role="status" className={cn("min-w-0 truncate", problem ? "text-warn" : "text-muted-foreground")}>
        {problem ?? (empty ? c.bounds(min, max) : "")}
      </span>
      <span className={cn("shrink-0 font-mono text-[11px] tabular-nums", length > max ? "text-warn" : "text-muted-foreground")}>
        {c.count(length, max)}
      </span>
    </p>
  );
}

/** Valider (the form's only high-contrast button) and Annuler at XS, the keys on the right; while it sends, « Application… ». */
function FormButtons({ pending, disabled, onCancel }: { pending: boolean; disabled: boolean; onCancel: () => void }) {
  const t = useT();
  const p = t.changes.proposal;
  return (
    <div className="mt-1 flex flex-wrap items-center gap-2">
      <Button type="submit" size="xs" disabled={disabled || pending}>
        {pending ? p.applying : p.confirm}
      </Button>
      <Button type="button" size="xs" variant="ghost" disabled={pending} onClick={onCancel}>
        {p.cancel}
      </Button>
      {!pending && <span className="ml-auto text-[11px] leading-4 text-muted-foreground">{t.chat.cards.keysHint}</span>}
    </div>
  );
}

/**
 * A segmented control (one choice among two or three short words): a radio group on a muted track, the chosen one
 * raised. `shown`: its label is written before it (« Type »); else it is the group's name only.
 */
function Segmented<V extends string | null>({
  label,
  value,
  options,
  onChange,
  shown = false,
}: {
  label: string;
  value: V;
  options: { value: V; label: string }[];
  onChange: (value: V) => void;
  shown?: boolean;
}) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      {shown && <span className={FIELD_LABEL}>{label}</span>}
      <div role="radiogroup" aria-label={label} className="inline-flex w-fit gap-0.5 rounded-lg bg-muted p-0.5">
        {options.map((o) => (
          <button
            key={o.value ?? "same"}
            type="button"
            role="radio"
            aria-checked={value === o.value}
            onClick={() => onChange(o.value)}
            className={cn(
              "h-5 rounded-md border px-2 text-xs outline-none focus-visible:ring-2 focus-visible:ring-ring/50",
              value === o.value
                ? "border-border bg-popover font-medium text-foreground"
                : "border-transparent text-muted-foreground hover:text-foreground",
            )}
          >
            {o.label}
          </button>
        ))}
      </div>
    </div>
  );
}

/**
 * René's « C'est fait » line for an applied card (the conversation map §4.1 C, §2.2 D; rev 2 layer 4b), as a page's
 * change says it; none for a need taken out of its request (the card says where it went) or an operation it does not tell.
 */
/**
 * René's line on a chat card the PO decided (René logic 1): « C'est fait : … » for a change applied, « Entendu, je
 * laisse tout en l'état » for one ignored, in his rule, at its place in the thread: the time of the click, live as on a
 * reload (`segments`). Code's words from the proposal's own record, in the PO's locale; never the model's.
 */
export function DecisionLine({ proposalId }: { proposalId: number }) {
  const t = useT();
  const proposal = useProposal(proposalId);
  const view = proposal.data;
  if (!view) return null;
  const line =
    view.status === "applied"
      ? (doneLine(view, t) ?? releasedLine(view, t) ?? t.changes.proposal.appliedChange)
      : view.status === "rejected"
        ? t.chat.organise.ignored
        : null;
  if (line === null) return null;
  return (
    <VoiceRule className="text-sm leading-relaxed">
      <p role="status">
        <TypedKeys at="000" text={line} />
      </p>
    </VoiceRule>
  );
}

/** A need taken out of its request, applied: where it went, the PO's choice (§3.10 H). */
function releasedLine(view: ProposalView, t: Dictionary): string | null {
  const { choice, need, source } = view.detail;
  return view.operation === "release" && choice && need && source ? t.changes.proposal.released[choice](need.statement, source.key) : null;
}

function doneLine(view: ProposalView, t: Dictionary): string | null {
  if (view.operation === "release" && view.detail.choice) return null;
  return organiseLine(factsOfProposal(view), t.chat.organise);
}

/**
 * What was applied and, while the change can still be undone, its « Annuler » (via the chat). A rename says the title
 * applied; a need taken out of its request, where it went (the PO's choice, §3.10 H), except on a compact chat card,
 * whose line in the thread says it (`DecisionLine`); the other operations say « Appliquée » (René's line says it in
 * words).
 */
function Applied({ view, compact }: { view: ProposalView; compact: boolean }) {
  const t = useT();
  const p = t.changes.proposal;
  const history = useHistory(view.target.key);
  const undo = useUndo("chat");
  const entry = history.data?.find((e) => e.id === view.entry_id);
  const rename = view.operation === "rename";
  const { choice, need, source } = view.detail;
  const said =
    view.operation === "release" && choice && need && source && !compact
      ? p.released[choice](need.statement, source.key)
      : rename
        ? p.applied(view.applied ?? "")
        : p.appliedChange;
  return (
    <div className="flex flex-col gap-2">
      <p className="flex flex-wrap items-center gap-2 text-xs text-ok">
        <span lang="fr">
          <Typed at="003" text={said} />
        </span>
        {entry?.undo.possible && (
          <Button size="xs" variant="outline" className="ml-auto text-foreground" disabled={undo.isPending} onClick={() => undo.mutate(entry.id)}>
            {rename ? p.undo : p.undoChange}
          </Button>
        )}
      </p>
      {entry?.undone_by != null && <p className="text-xs text-muted-foreground">{rename ? p.undone : p.undoneChange}</p>}
      {undo.isError && <ErrorNote error={undo.error} byStatus={{ 409: t.changes.history.undoConflict }} tone="warn" />}
    </div>
  );
}
