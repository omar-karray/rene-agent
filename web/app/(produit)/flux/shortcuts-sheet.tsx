"use client";

import { Fragment, type ReactNode } from "react";
import { useT } from "@/components/locale";
import { Kbd } from "@/components/kit/kbd";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";

/*
 * Where the feed's keys are told (design-2/flux/spec.md § 5, board 4): a quiet footer under the list (j k, o, u, x, ?),
 * and « ? »'s sheet, every key in four groups. Under 560 px the footer keeps j/k, o, u and ?.
 */

/** The pane's footer: the keys the PO uses most, « ? » for the rest. */
export function KeyHints({ onHelp }: { onHelp: () => void }) {
  const t = useT();
  const k = t.flux.inbox.keys;
  return (
    <div aria-label={k.hints} role="note" className="flex h-8 shrink-0 items-center gap-3 overflow-hidden border-t px-4 text-xs whitespace-nowrap text-muted-foreground">
      <Hint keys={["J", "K"]}>{k.navigate}</Hint>
      <Hint keys={["O"]}>{k.open}</Hint>
      <Hint keys={["U"]}>{k.read}</Hint>
      <Hint keys={["X"]} wide>
        {k.select}
      </Hint>
      <button type="button" onClick={onHelp} className="inline-flex items-center gap-1 rounded outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/50">
        <Kbd>?</Kbd>
        {k.all}
      </button>
    </div>
  );
}

function Hint({ keys, wide = false, children }: { keys: string[]; wide?: boolean; children: ReactNode }) {
  return (
    <span className={wide ? "inline-flex items-center gap-1 @max-[35rem]/feed:hidden" : "inline-flex items-center gap-1"}>
      {keys.map((key) => (
        <Kbd key={key}>{key}</Kbd>
      ))}
      {children}
    </span>
  );
}

export function ShortcutsSheet({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const t = useT();
  const k = t.flux.inbox.keys;
  const n = k.names;
  const l = k.lines;
  const groups: { title: string; lines: [string[], string][] }[] = [
    {
      title: k.groups.navigate,
      lines: [
        [["J"], l.next],
        [["K"], l.previous],
        [["O"], l.open],
        [[n.enter], l.enter],
        [[n.escape], l.escape],
      ],
    },
    {
      title: k.groups.read,
      lines: [
        [["U"], l.toggleRead],
        [[n.shift, "U"], l.markViewRead],
      ],
    },
    {
      title: k.groups.select,
      lines: [
        [["X"], l.check],
        [[n.shift, "J"], l.extend],
        [["A"], l.analyse],
      ],
    },
    {
      title: k.groups.panes,
      lines: [
        [["["], l.feed],
        [["]"], l.backlog],
        [["/"], l.search],
        [["?"], l.help],
      ],
    },
  ];
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent closeLabel={k.close} className="sm:max-w-[640px]">
        <DialogHeader>
          <DialogTitle>{k.sheet}</DialogTitle>
          <DialogDescription>{k.sheetHint}</DialogDescription>
        </DialogHeader>
        <div className="grid gap-x-10 gap-y-6 sm:grid-cols-2">
          {groups.map((group) => (
            <section key={group.title} className="flex flex-col gap-2">
              <h3 className="text-[11px] font-medium tracking-wide text-muted-foreground uppercase">{group.title}</h3>
              <dl className="grid grid-cols-[5.5rem_1fr] items-center gap-x-3 gap-y-2 text-sm">
                {group.lines.map(([keys, what]) => (
                  <Fragment key={what}>
                    <dt className="flex gap-1">
                      {keys.map((key) => (
                        <Kbd key={key}>{key}</Kbd>
                      ))}
                    </dt>
                    <dd>{what}</dd>
                  </Fragment>
                ))}
              </dl>
            </section>
          ))}
        </div>
      </DialogContent>
    </Dialog>
  );
}
