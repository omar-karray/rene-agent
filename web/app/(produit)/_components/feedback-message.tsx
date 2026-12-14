"use client";

import { useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import { QuoteMark } from "@/components/kit/panel/quote-mark";
import { markRanges, piecesOf, type Cite, type MarkRange } from "@/components/kit/panel/quote-ranges";
import { Button } from "@/components/ui/button";
import { FOLD_LINES, foldOf, paragraphsOf, withSubject, type Paragraph } from "@/lib/feedback-panel";
import type { Dictionary } from "@/lib/i18n/fr";
import { cn } from "@/lib/utils";
import { useReducedMotion } from "./chat/use-reveal";

/*
 * The customer's message (M1, spec § 2): the hero of the panel, no box, no title, 16/26. Its subject line on its own,
 * then its paragraphs. Plain text: React escapes it, line breaks kept (rule 11). Past 9 lines it folds behind a fade,
 * « Lire tout » and the lines it hides. The words René cites for a need carry his band (`QuoteMark`): neutral words,
 * violet band; hovering the need's card deepens its band. A click on a card's quote unfolds the message if needed and
 * brings the words into view (`focus`); a hover never scrolls.
 */

/** The message's line height in px: `leading-relaxed` at 16 px. */
const LINE_PX = 26;
/** The folded height: 9 lines. */
const FOLDED_PX = FOLD_LINES * LINE_PX;

export function FeedbackMessage({
  text,
  language,
  cites,
  linked,
  hidden,
  focus,
  t,
}: {
  text: string;
  language: string | null;
  /** The quotes the needs cite, by need (none for a flagged feedback: nothing is marked). */
  cites: readonly Cite[];
  /** The need hovered or focused: its marks deepen. */
  linked: number | null;
  /** A need whose quote a live reading has not reached yet: its marks at zero width. */
  hidden: (need: number) => boolean;
  /** The need whose words to bring into view, with a counter so the same need can be asked twice. */
  focus: { need: number; n: number } | null;
  t: Dictionary;
}) {
  const ft = t.feedback;
  const id = useId();
  const reduced = useReducedMotion();
  const { subject, body } = useMemo(() => withSubject(paragraphsOf(text)), [text]);
  const ranges = useMemo(() => markRanges(text, cites), [text, cites]);

  // The fold: measured from the rendered text, again when the panel's width changes it.
  const box = useRef<HTMLDivElement>(null);
  const [height, setHeight] = useState(0);
  useLayoutEffect(() => {
    const el = box.current;
    if (!el) return;
    const measure = () => setHeight(el.scrollHeight);
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    return () => observer.disconnect();
  }, [text]);
  const fold = foldOf(height, LINE_PX);
  const [open, setOpen] = useState(false);
  const folded = fold.folds && !open;

  // A card's quote clicked: unfold, then bring its words into view.
  const [asked, setAsked] = useState(focus);
  if (focus !== asked) {
    setAsked(focus);
    if (focus && fold.folds) setOpen(true);
  }
  useEffect(() => {
    if (!focus) return;
    const mark = box.current?.querySelector(`[data-item="${focus.need}"]`);
    mark?.scrollIntoView({ block: "center", behavior: reduced ? "auto" : "smooth" });
  }, [focus, reduced]);

  const paragraph = (p: Paragraph, className: string) => (
    <p key={p.start} className={cn("whitespace-pre-line", className)}>
      <Pieces text={text} paragraph={p} ranges={ranges} linked={linked} hidden={hidden} />
    </p>
  );
  return (
    <section aria-label={ft.text} className="flex flex-col gap-2">
      <div
        ref={box}
        id={id}
        lang={language ?? undefined}
        style={folded ? { maxHeight: FOLDED_PX } : undefined}
        className={cn(
          "relative text-base leading-relaxed",
          folded &&
            "overflow-hidden after:pointer-events-none after:absolute after:inset-x-0 after:bottom-0 after:h-12 after:bg-gradient-to-t after:from-background after:to-transparent",
        )}
      >
        {subject && paragraph(subject, "font-medium")}
        {body.map((p) => paragraph(p, "mt-3 first:mt-0"))}
      </div>
      {fold.folds && (
        <div className="flex items-center justify-between gap-3">
          <Button
            variant="ghost"
            size="xs"
            aria-expanded={open}
            aria-controls={id}
            onClick={() => setOpen((v) => !v)}
            className="-ml-2 text-xs"
          >
            {open ? <ChevronUp aria-hidden /> : <ChevronDown aria-hidden />}
            {open ? ft.readLess : ft.readAll}
          </Button>
          {!open && <span className="text-xs text-muted-foreground">{ft.moreLines(fold.more)}</span>}
        </div>
      )}
    </section>
  );
}

/** A paragraph's words, the cited ones marked for their need. */
function Pieces({
  text,
  paragraph,
  ranges,
  linked,
  hidden,
}: {
  text: string;
  paragraph: Paragraph;
  ranges: readonly MarkRange[];
  linked: number | null;
  hidden: (need: number) => boolean;
}) {
  return piecesOf(text, paragraph.start, paragraph.text.length, ranges).map((piece, i) =>
    piece.item === null ? (
      <span key={i}>{piece.text}</span>
    ) : (
      <QuoteMark key={i} item={piece.item} linked={linked === piece.item} hidden={hidden(piece.item)}>
        {piece.text}
      </QuoteMark>
    ),
  );
}
