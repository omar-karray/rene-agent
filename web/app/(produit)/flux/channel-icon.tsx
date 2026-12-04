import { Inbox, Mail, MessageSquare, MonitorSmartphone, type LucideIcon } from "lucide-react";
import type { Channel } from "@/lib/product";
import { cn } from "@/lib/utils";

const ICONS: Record<Channel, LucideIcon> = {
  email: Mail,
  intake: Inbox,
  comment: MessageSquare,
  inapp: MonitorSmartphone,
};

/** A channel's icon, decorative: the channel's name is always written next to it or given as a label. */
export function ChannelIcon({ channel, className }: { channel: Channel; className?: string }) {
  const Icon = ICONS[channel];
  return <Icon aria-hidden className={cn("size-3.5 shrink-0", className)} />;
}
