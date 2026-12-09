"use client";

import { useEffect, useId, useLayoutEffect, useRef, useState, type KeyboardEvent, type RefObject } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import { ObjectKey } from "@/components/object-key";
import { assistantApi, type RefOption } from "@/lib/assistant";
import type { Dictionary } from "@/lib/i18n/fr";
import { insertKey, mentionAt } from "@/lib/mention";
import { cn } from "@/lib/utils";

const DEBOUNCE_MS = 150;

function useDebounced<T>(value: T, ms: number): T {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = window.setTimeout(() => setSettled(value), ms);
    return () => window.clearTimeout(timer);
  }, [value, ms]);
  return settled;
}

export type MentionPicker = {
  open: boolean;
  listId: string;
  options: readonly RefOption[];
  active: number;
  activeId: string | undefined;
  status: "searching" | "failed" | "ready";
  choose: (option: RefOption) => void;
  hover: (index: number) => void;
  /** Follows the caret (the textarea's change and select events). */
  track: (input: HTMLTextAreaElement) => void;
  /** The textarea lost the focus: the list closes. */
  leave: () => void;
  /** ↑ ↓, Enter or Tab, Esc while the list is open; true when the key was the picker's. */
  onKeyDown: (e: KeyboardEvent<HTMLTextAreaElement>) => boolean;
};

/**
 * René's `@` picker on the composer: the `@query` the caret is in (lib/mention.ts), the objects the API finds for it
 * (`GET /assistant/refs`, code, debounced), the row the keys move to, and the pick, which writes the object's typed key
 * in place of `@query` and tells `onPick` (the chat makes it the subject). Esc closes the list until that `@` is gone.
 */
export function useMentionPicker(
  value: string,
  onChange: (value: string) => void,
  input: RefObject<HTMLTextAreaElement | null>,
  onPick?: (option: RefOption) => void,
): MentionPicker {
  const listId = useId();
  const [caret, setCaret] = useState<number | null>(null);
  const [closedAt, setClosedAt] = useState<number | null>(null); // the `@` Esc closed
  const [cursor, setCursor] = useState({ query: "", index: 0 });
  const placed = useRef<number | null>(null); // where the caret goes once a pick is rendered

  const mention = caret === null ? null : mentionAt(value, caret);
  const open = mention !== null && mention.start !== closedAt;
  const query = useDebounced(mention?.query ?? "", DEBOUNCE_MS);
  const found = useQuery({
    queryKey: ["assistant-refs", query],
    queryFn: () => assistantApi.refs(query),
    enabled: open,
    placeholderData: keepPreviousData,
    staleTime: 30_000,
    retry: false,
  });
  const options = open ? (found.data ?? []) : [];
  const active = cursor.query === query ? Math.min(cursor.index, Math.max(options.length - 1, 0)) : 0;

  useLayoutEffect(() => {
    const at = placed.current;
    if (at === null || !input.current) return;
    placed.current = null;
    input.current.setSelectionRange(at, at);
  }, [value, input]);

  function choose(option: RefOption) {
    if (!mention) return;
    const next = insertKey(value, mention, option.ref);
    placed.current = next.caret;
    setCaret(next.caret);
    onChange(next.text);
    onPick?.(option);
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>): boolean {
    if (!open || !mention) return false;
    if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation(); // the window's Esc (stop, then reduce) waits for the next press
      setClosedAt(mention.start);
      return true;
    }
    const n = options.length;
    if (n === 0 || e.nativeEvent.isComposing) return false;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      setCursor({ query, index: (active + (e.key === "ArrowDown" ? 1 : n - 1)) % n });
      return true;
    }
    if ((e.key === "Enter" || e.key === "Tab") && !e.shiftKey) {
      e.preventDefault();
      choose(options[active]);
      return true;
    }
    return false;
  }

  return {
    open,
    listId,
    options,
    active,
    activeId: open && options.length > 0 ? `${listId}-${active}` : undefined,
    status: found.isError ? "failed" : found.isFetching && options.length === 0 ? "searching" : "ready",
    choose,
    hover: (index) => setCursor({ query, index }),
    track: (el) => {
      const at = el.selectionStart;
      setCaret(at);
      if (!mentionAt(el.value, at)) setClosedAt(null); // that `@` is gone: the next one opens the list
    },
    leave: () => setCaret(null),
    onKeyDown,
  };
}

/** A row's second line, from the facts code read: the type, then what tells two objects apart. */
function hintText(option: RefOption, t: Dictionary): string {
  const { kind, feedback, requests, channel, status, segment } = option.hint;
  const m = t.chat.mention;
  return [
    t.chat.subject.types[option.type],
    kind && m.kinds[kind],
    feedback !== null && m.feedback(feedback),
    requests !== null && m.requests(requests),
    channel && t.common.channels[channel],
    status && t.stories.statusShort[status],
    segment && t.common.segments[segment],
  ]
    .filter(Boolean)
    .join(" · ");
}

/**
 * The picker's list, above the composer: one row per object, its key in its type's ink (IBM Plex Mono), its label, and
 * its type with a fact or two. Neutral colours: code found these rows, René wrote none of them. A listbox the textarea
 * points into (`aria-activedescendant`), so the focus never leaves the text; a click picks without blurring it.
 * `placement`: above its field (the chat's composer, the default) or below it (the console's assistant workbench).
 */
export function MentionList({ picker, t, placement = "above" }: { picker: MentionPicker; t: Dictionary; placement?: "above" | "below" }) {
  const { open, options, active, activeId, listId, status } = picker;

  useEffect(() => {
    if (activeId) document.getElementById(activeId)?.scrollIntoView({ block: "nearest" });
  }, [activeId]);

  if (!open) return null;
  const empty = status === "failed" ? t.chat.mention.failed : status === "searching" ? t.chat.mention.searching : t.chat.mention.none;
  return (
    <div
      className={cn(
        "absolute inset-x-0 z-10 overflow-hidden rounded-xl border bg-popover text-popover-foreground shadow-[0_8px_24px_-12px_rgb(0_0_0/0.25)] dark:shadow-[0_12px_32px_-12px_rgb(0_0_0/0.8)]",
        placement === "above" ? "bottom-full mb-2" : "top-full mt-2",
      )}
    >
      <ul id={listId} role="listbox" aria-label={t.chat.mention.label} className="scroll-thin max-h-[min(16rem,40vh)] overflow-y-auto p-1">
        {options.map((option, i) => (
          <li
            key={option.ref}
            id={`${listId}-${i}`}
            role="option"
            aria-selected={i === active}
            onMouseDown={(e) => {
              e.preventDefault(); // the textarea keeps the focus and the caret
              picker.choose(option);
            }}
            onMouseMove={() => i !== active && picker.hover(i)}
            className={cn("flex cursor-pointer items-baseline gap-2 rounded-lg px-2 py-1.5 text-sm", i === active && "bg-muted")}
          >
            <ObjectKey type={option.type} label={option.ref} className="shrink-0 text-xs" />
            <span className="min-w-0 flex-1 truncate" lang="fr">
              {option.label}
            </span>
            <span className="shrink-0 text-xs text-muted-foreground">{hintText(option, t)}</span>
          </li>
        ))}
      </ul>
      {options.length === 0 && (
        <p role="status" className="flex items-center gap-2 px-3 py-2 text-xs text-muted-foreground">
          {status === "searching" && <Loader2 className="size-3.5 animate-spin" aria-hidden />}
          {empty}
        </p>
      )}
      <p className="border-t px-3 py-1 text-[11px] text-muted-foreground max-sm:sr-only">{t.chat.mention.keys}</p>
    </div>
  );
}
