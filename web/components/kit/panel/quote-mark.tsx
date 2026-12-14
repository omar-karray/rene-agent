import type { ReactNode } from "react";

/**
 * The source's own words an item cites, marked in the source text (`Panel/Quote mark`): a translucent band of the
 * agent's violet across the line, a 2 px violet line under it (globals.css `.quote-mark`, `--ai-mark`; the design
 * round's board 8), the words left in the text's own ink: the band says « the agent chose these », the words stay the
 * customer's. `linked`: its item is hovered or focused, the band deepens (`--ai-mark-strong`). `hidden`: not reached yet
 * by a live reading, the band at zero width; it grows when it shows (240 ms, none when less motion is asked).
 */
export function QuoteMark({
  item,
  linked = false,
  hidden = false,
  children,
}: {
  /** The citing item's number, from 0: `data-item`, for the panel to find and scroll to it. */
  item: number;
  linked?: boolean;
  hidden?: boolean;
  children: ReactNode;
}) {
  return (
    <mark
      data-slot="quote-mark"
      data-item={item}
      data-linked={linked || undefined}
      data-hidden={hidden || undefined}
      className="quote-mark"
    >
      {children}
    </mark>
  );
}
