"use client";

import {
  useEffect,
  useEffectEvent,
  useId,
  useLayoutEffect,
  useMemo,
  useRef,
  type ClipboardEvent,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { cn } from "@/lib/utils";
import { drawRuns, drawnText, placeCaret, rangeOffsets, selectionOffsets, showsRuns } from "./editable";
import { deletionSpan, splice, type Span } from "./edits";
import { record, redo, startHistory, undo, type EditSort, type History } from "./history";
import type { MarkedWords } from "./marked-text";
import { markedRuns, wordCounts, type RunBy } from "./runs";

/*
 * The marked edit (ADR-127 rule 5, the owner's board 2): one field for a text the agent wrote and a person edits. The
 * agent's words stay violet, the person's insertions land on their band, the agent's words they remove stay struck
 * while the field is open; the caret is the person's colour, the well's ring turns theirs while they type. No product
 * words and no API call: the caller gives the texts, the words, and what Enter and Esc do.
 *
 * The browser never edits the runs itself: every key, paste or cut is applied to the text (edits.ts), the runs are
 * computed again (runs.ts) and drawn (editable.ts), the caret put back where the edit left it. Only an input method's
 * composition (dead keys, accents) types natively; its text is read back when it ends. Undo and redo are the field's
 * own (history.ts): redrawing clears the browser's.
 *
 * Keyboard: Tab reaches it (role textbox); Enter saves a one-line field, ⌘/Ctrl+Enter a long one; Esc cancels; ⌘Z and
 * ⇧⌘Z undo and redo inside the field; the caret moves through both writers' words alike. Screen readers: the label,
 * a description of who wrote what (`describe`, counts by code), and each run said around its words (`words`).
 */

export function MarkedEdit({
  base,
  value,
  onChange,
  onSubmit,
  onCancel,
  multiline = false,
  label,
  words,
  describe,
  leading,
  autoFocus = false,
  invalid = false,
  lang,
  className,
}: {
  /** The agent's last words: what the person's words are marked against. "" when the person wrote it all. */
  base: string;
  value: string;
  onChange: (value: string) => void;
  /** Enter (one line) or ⌘/Ctrl+Enter (multiline). */
  onSubmit?: () => void;
  /** Esc. */
  onCancel?: () => void;
  multiline?: boolean;
  /** The field's accessible name (« Besoin 2, écrit par … »). */
  label: string;
  words: MarkedWords;
  /** A sentence for screen readers saying who wrote what, from each writer's word count. */
  describe?: (counts: Record<RunBy, number>) => string;
  /** The mark of who wrote the saved words, before the first line. */
  leading?: ReactNode;
  autoFocus?: boolean;
  invalid?: boolean;
  lang?: string;
  className?: string;
}) {
  const root = useRef<HTMLDivElement>(null);
  const runs = useMemo(() => markedRuns(base, value), [base, value]);
  const history = useRef<History>(startHistory({ value, caret: value.length }));
  const caretAfterDraw = useRef<number | null>(null);
  const composing = useRef(false);
  const descriptionId = useId();

  // Draw what the text now is, and put the caret where the edit left it.
  useLayoutEffect(() => {
    const el = root.current;
    if (!el || composing.current) return;
    const redrawn = !showsRuns(el, runs, words);
    if (redrawn) drawRuns(el, runs, words);
    const caret = caretAfterDraw.current;
    caretAfterDraw.current = null;
    if (caret !== null && el.ownerDocument.activeElement === el) placeCaret(el, caret);
    if (history.current.present.value !== value) {
      // set from outside (the caller reset it): a step of its own
      history.current = record(history.current, { value, caret: value.length }, "other", performance.now());
    }
  }, [runs, words, value]);

  useEffect(() => {
    const el = root.current;
    if (!autoFocus || !el) return;
    el.focus();
    placeCaret(el, drawnText(el).length);
  }, [autoFocus]);

  const commit = (next: { value: string; caret: number }, sort: EditSort) => {
    history.current = record(history.current, next, sort, performance.now());
    caretAfterDraw.current = next.caret;
    if (next.value !== value) onChange(next.value);
    else if (root.current) placeCaret(root.current, next.caret);
  };

  const replace = (span: Span, insert: string, sort: EditSort) => commit(splice(value, span, insert), sort);

  const travel = (step: (h: History) => History) => {
    const moved = step(history.current);
    if (moved === history.current) return;
    history.current = moved;
    caretAfterDraw.current = moved.present.caret;
    onChange(moved.present.value);
  };

  const oneLine = (text: string) => (multiline ? text : text.replace(/\s*[\r\n]+\s*/g, " "));

  // The native `beforeinput` (React's `onBeforeInput` is its own event, without `inputType`).
  const onBeforeInput = useEffectEvent((native: InputEvent) => {
    const el = root.current;
    if (!el || native.isComposing || native.inputType === "insertCompositionText") return; // the input method types
    native.preventDefault();
    const selection = selectionOffsets(el);
    const collapsed = selection.start === selection.end;
    const kind = native.inputType;
    if (kind === "historyUndo") return travel(undo);
    if (kind === "historyRedo") return travel(redo);
    if (kind === "insertText") return replace(selection, oneLine(native.data ?? ""), "insert");
    if (kind === "insertParagraph" || kind === "insertLineBreak") {
      if (multiline) replace(selection, "\n", "insert");
      return;
    }
    if (kind === "insertReplacementText" || kind === "insertFromYank") {
      const target = native.getTargetRanges()[0];
      const text = native.data ?? native.dataTransfer?.getData("text/plain") ?? "";
      return replace(target ? rangeOffsets(el, target) : selection, oneLine(text), "other");
    }
    if (kind.startsWith("delete") && kind !== "deleteByDrag" && kind !== "deleteByCut") {
      const span = collapsed ? deletionSpan(value, selection.start, kind) : selection;
      if (span) replace(span, "", "delete");
    }
    // anything else (formatting, a drop, a link) is refused: the field holds plain text
  });

  useEffect(() => {
    const el = root.current;
    if (!el) return;
    const listen = (event: InputEvent) => onBeforeInput(event);
    el.addEventListener("beforeinput", listen);
    return () => el.removeEventListener("beforeinput", listen);
  }, []);

  const onPaste = (event: ClipboardEvent<HTMLDivElement>) => {
    event.preventDefault();
    const el = root.current;
    if (el) replace(selectionOffsets(el), oneLine(event.clipboardData.getData("text/plain")), "other");
  };

  const onCut = (event: ClipboardEvent<HTMLDivElement>) => {
    const el = root.current;
    if (!el) return;
    const selection = selectionOffsets(el);
    if (selection.start === selection.end) return;
    event.preventDefault();
    event.clipboardData.setData("text/plain", value.slice(selection.start, selection.end));
    replace(selection, "", "delete");
  };

  // An input method's text, read back once it is done (browsers end a composition before or after its last input).
  const readBack = () => {
    const el = root.current;
    if (!el || composing.current) return;
    const typed = drawnText(el);
    if (typed !== value) commit({ value: oneLine(typed), caret: selectionOffsets(el).start }, "insert");
  };

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.nativeEvent.isComposing) return;
    const mod = event.metaKey || event.ctrlKey;
    if (event.key === "Escape" && onCancel) {
      event.preventDefault();
      event.stopPropagation();
      onCancel();
    } else if (event.key === "Enter" && (!multiline || mod)) {
      event.preventDefault();
      onSubmit?.();
    } else if (mod && event.key.toLowerCase() === "z") {
      event.preventDefault();
      travel(event.shiftKey ? redo : undo);
    } else if (event.ctrlKey && !event.metaKey && event.key.toLowerCase() === "y") {
      event.preventDefault();
      travel(redo);
    }
  };

  const description = describe?.(wordCounts(runs));
  return (
    <div
      data-slot="marked-edit"
      className={cn(
        "relative rounded-md bg-muted px-2 py-1.5 ring-1 ring-input transition-shadow ring-inset focus-within:ring-po-line",
        invalid && "ring-destructive/60 focus-within:ring-destructive/60",
        className,
      )}
    >
      {leading && (
        <span aria-hidden className="pointer-events-none absolute top-1.5 left-2 flex h-[1lh] items-center">
          {leading}
        </span>
      )}
      <div
        ref={root}
        role="textbox"
        tabIndex={0}
        contentEditable
        suppressContentEditableWarning
        spellCheck
        lang={lang}
        aria-label={label}
        aria-multiline={multiline || undefined}
        aria-invalid={invalid || undefined}
        aria-describedby={description ? descriptionId : undefined}
        onInput={readBack}
        onCompositionStart={() => (composing.current = true)}
        onCompositionEnd={() => {
          composing.current = false;
          readBack();
        }}
        onPaste={onPaste}
        onCut={onCut}
        onDrop={(event) => event.preventDefault()}
        onKeyDown={onKeyDown}
        className={cn(
          "min-h-[1lh] w-full break-words whitespace-pre-wrap caret-po outline-none",
          leading ? "indent-4" : undefined,
        )}
      />
      {description && (
        <span id={descriptionId} hidden>
          {description}
        </span>
      )}
    </div>
  );
}
