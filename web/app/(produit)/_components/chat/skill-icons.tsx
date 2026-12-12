import { Blocks, CalendarCheck, FolderTree, NotebookPen, ScanSearch } from "lucide-react";

/**
 * One icon per skill (owner, 2026-12-12): beside the skill's title in the chip and in its menu, and alone with its
 * chevron when the composer is narrow (`COMPACT_WORDS`). A skill shipped without one here, and the chip with no skill
 * (« Compétence »), wear the generic one.
 */
export function SkillIcon({ name, className }: { name: string | null; className?: string }) {
  switch (name) {
    case "analyser":
      return <ScanSearch className={className} aria-hidden />;
    case "organiser":
      return <FolderTree className={className} aria-hidden />;
    case "point":
      return <CalendarCheck className={className} aria-hidden />;
    case "story":
      return <NotebookPen className={className} aria-hidden />;
    default:
      return <Blocks className={className} aria-hidden />;
  }
}

/**
 * The composer's row is a container (`@container/composer`, chat-thread.tsx); below 22rem (the window near its 360 px
 * minimum) the model and skill chips drop their words and keep their icon and chevron, the words staying in their
 * aria-label and tooltip.
 */
export const COMPACT_WORDS = "@max-[22rem]/composer:hidden";
