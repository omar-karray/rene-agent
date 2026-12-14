import type { ComponentProps, ReactNode } from "react";

import { CardFrame } from "@/components/kit/card/card-frame";
import { CHAT_CARD_LOOKS, type ChatCardKind } from "./card-look";

/**
 * A chat card in its kind's look (`CHAT_CARD_LOOKS`): the kit's frame, its head on a band, and its footer band when the
 * kind has one (a draft waiting on the PO: its answers there); a decided one is head and body only.
 */
export function ChatCard({
  kind,
  footer,
  ...props
}: Omit<ComponentProps<typeof CardFrame>, "look" | "footer"> & { kind: ChatCardKind; footer?: ReactNode }) {
  const { look, footer: banded } = CHAT_CARD_LOOKS[kind];
  return <CardFrame look={look} footer={banded ? footer : undefined} {...props} />;
}

/**
 * A draft's frame while René writes it and its data loads: the head's title, four lines and the footer's answers under
 * the shimmer, so the card does not jump when it comes.
 */
export function ChatCardLoading({ label }: { label: string }) {
  return (
    <ChatCard
      kind="draft"
      aria-busy
      aria-label={label}
      head={<span className="chip-shimmer my-0.5 block h-4 w-3/4 rounded-sm" />}
      footer={<span className="chip-shimmer my-0.5 block h-5 w-56 rounded-md" />}
    >
      {[100, 92, 96, 60].map((width) => (
        <span key={width} className="chip-shimmer block h-3.5 rounded-sm" style={{ width: `${width}%` }} />
      ))}
    </ChatCard>
  );
}
