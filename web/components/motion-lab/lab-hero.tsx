import { cn } from "@/lib/utils";
import { LabMark } from "./lab-mark";
import type { VariantId } from "./variants";

/*
 * The stacked hero (today's `ReneHero` layout: the mark, the name, the violet line, centred) playing one of the port's
 * intros: the mark takes the intro's class, the name `.rene-in-name`, the line `.rene-in-line` (SPEC.md §6). `play`
 * remounts all three, so Replay restarts the words with the mark.
 */
export function LabHero({
  intro,
  name,
  line,
  size,
  play,
  reduced,
  className,
  nameClassName = "text-2xl leading-tight font-semibold tracking-[-0.03em] text-foreground",
  lineClassName = "text-sm text-ai",
}: {
  intro: VariantId;
  name: string;
  line: string;
  size: number;
  play: number;
  reduced: boolean;
  className?: string;
  nameClassName?: string;
  lineClassName?: string;
}) {
  return (
    <div key={`${intro}-${play}`} className={cn("flex flex-col items-center gap-1 text-center", className)} data-take="intro">
      <LabMark shape="eight" variantId={intro} size={size} play={play} reduced={reduced} className="mb-2" />
      <p className={cn("rene-in-name", nameClassName)}>{name}</p>
      <p className={cn("rene-in-line", lineClassName)}>{line}</p>
    </div>
  );
}
