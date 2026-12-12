import { cn } from "@/lib/utils";
import { EIGHT, petalStyle } from "./rene-mark";

/*
 * René's entrance (SPEC.md §3 (b), owner's pick 2026-12-11), about 2.7 s, played once on mount: the eight's petals
 * arrive in turn clockwise from the top (scale 0.45 → 1 about the centre and fade in, 0.5 s, 70 ms apart), the name
 * rises 8 px and fades in (0.8 s), the violet tagline fades in (1.1 s), then one trade beat (the cross petals shorten
 * about their bases and return, 1.7 s → 2.7 s), and the mark rests on Even 3.2. Reduced motion: the final state at once
 * (globals.css). The words are props: the kit names no product.
 */

export function ReneHero({
  name,
  tagline,
  size = 64,
  className,
}: {
  name: string;
  tagline: string;
  /** The mark's size in px (the eight: 24 and up). */
  size?: number;
  className?: string;
}) {
  return (
    <div className={cn("rene-hero flex flex-col items-center gap-1 text-center", className)}>
      <svg viewBox="0 0 64 64" width={size} height={size} fill="currentColor" aria-hidden className="mb-2 shrink-0 text-ai">
        {EIGHT.map((p, i) => (
          <g key={p.d} className="rene-arrive" style={{ transformOrigin: "32px 32px", animationDelay: `${(70 * i) / 1000}s` }}>
            <path className={`rene-petal ${p.group}`} style={petalStyle(p)} d={p.d} />
          </g>
        ))}
      </svg>
      <p className="rene-name text-2xl leading-tight font-semibold tracking-[-0.03em] text-foreground">{name}</p>
      <p className="rene-line text-sm text-ai">{tagline}</p>
    </div>
  );
}
