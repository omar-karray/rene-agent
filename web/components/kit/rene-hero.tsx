import { cn } from "@/lib/utils";
import { EIGHT, petalStyle } from "./rene-geometry";

/*
 * René's intro (SPEC.md §6, the owner's sealed set 2026-12-12), played once as it shows, then the eight at rest:
 * - `relay` (`intro-relay`, the main one, 1.44 s): the thinking motion, born. The cross grows out of its bases to a 3 %
 *   overshoot, dips 1 % and lands, each petal 60 ms after its clockwise neighbour; the diagonals follow 0.36 s later,
 *   two thirds up the cross's rise, and land the same way. The sign-in.
 * - `turn` (`intro-turn`, the secondary one, 1.35 s): the four turns into the eight. The diagonals fade in at 72 % and
 *   turn 90° into place (the whole mark, on its wrapper), the cross grows out of its bases from 0.45 s, 60 ms apart.
 *   The chat's empty new conversation.
 * The words follow: the name rises 8 px and fades in (0.6 s from 0.45 s, `.rene-in-name`), the line fades in (0.6 s
 * from 0.75 s, `.rene-in-line`). Less motion asked: a single 300 ms fade of the still mark, the words at once
 * (globals.css). The words are props: the kit names no product.
 */

export type ReneIntro = "relay" | "turn";

const INTRO_CLASS: Record<ReneIntro, string> = {
  relay: "rene-intro rene-in-relay",
  turn: "rene-intro rene-in-turn",
};

/** The classes the intro's words take, for a host that lays them out itself (the sign-in's wordmark). */
export const INTRO_WORDS = { name: "rene-in-name", line: "rene-in-line" } as const;

/** The eight playing an intro once (decorative: the name beside it says who). */
export function ReneIntroMark({ intro = "relay", size, className }: { intro?: ReneIntro; size: number; className?: string }) {
  return (
    <svg
      viewBox="0 0 64 64"
      width={size}
      height={size}
      fill="currentColor"
      aria-hidden
      data-shape="eight"
      data-intro={intro}
      className={cn("rene-mark shrink-0 text-ai", INTRO_CLASS[intro], className)}
    >
      <g className="rene-in-wrap">
        {EIGHT.map((p) => (
          <path key={p.d} className={`rene-petal ${p.group}`} style={petalStyle(p)} d={p.d} />
        ))}
      </g>
    </svg>
  );
}

/** The stacked hero: the mark, the name, the violet line, centred; the intro played once as it shows. */
export function ReneHero({
  name,
  tagline,
  size = 64,
  intro = "relay",
  className,
}: {
  name: string;
  tagline: string;
  /** The mark's size in px (the eight: 24 and up; the spec's intros are drawn for 40 to 96). */
  size?: number;
  intro?: ReneIntro;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-col items-center gap-1 text-center", className)} data-hero={intro}>
      <ReneIntroMark intro={intro} size={size} className="mb-2" />
      <p className={cn(INTRO_WORDS.name, "text-2xl leading-tight font-semibold tracking-[-0.03em] text-foreground")}>{name}</p>
      <p className={cn(INTRO_WORDS.line, "text-sm text-ai")}>{tagline}</p>
    </div>
  );
}
