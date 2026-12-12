import type { Metadata } from "next";
import type { ReactNode } from "react";
import { ReneHero } from "@/components/kit/rene-hero";
import { ReneMark, type ReneMotion } from "@/components/kit/rene-mark";

export const metadata: Metadata = { title: "René's mark · kit preview", robots: { index: false } };

const SIZES = [12, 16, 20, 24, 32, 64];
const MOTIONS: readonly ReneMotion[] = ["rest", "working", "waiting"];

function Row({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-xs font-medium tracking-wide text-muted-foreground uppercase">{title}</h2>
      <div className="flex flex-wrap items-end gap-8">{children}</div>
    </section>
  );
}

function Cell({ label, children, id }: { label: string; children: ReactNode; id?: string }) {
  return (
    <figure id={id} className="flex flex-col items-center gap-2">
      {children}
      <figcaption className="font-mono text-[11px] text-muted-foreground">{label}</figcaption>
    </figure>
  );
}

/**
 * René's mark in every size and state (`/kit-preview/rene-mark`), in English: the eight from 24 px and the four below,
 * the loops (working: G on the eight; waiting: B on the eight; the wave on the four), and the hero's entrance (reload to
 * play it again). The page the motion check films.
 */
export default function Page() {
  return (
    <main lang="en" className="mx-auto flex w-full max-w-5xl flex-col gap-10 p-10">
      <h1 className="text-xl font-semibold tracking-tight">René&apos;s mark</h1>
      <Row title="Sizes, at rest">
        {SIZES.map((size) => (
          <Cell key={size} label={`${size} px`} id={`size-${size}`}>
            <ReneMark size={size} />
          </Cell>
        ))}
      </Row>
      {MOTIONS.filter((m) => m !== "rest").map((motion) => (
        <Row key={motion} title={`Motion: ${motion}`}>
          {[12, 16, 40, 128].map((size) => (
            <Cell key={size} label={`${size} px`} id={`${motion}-${size}`}>
              <ReneMark size={size} motion={motion} />
            </Cell>
          ))}
        </Row>
      ))}
      <Row title="In the text colour">
        <Cell label="tone current, 16 px">
          <span className="text-foreground">
            <ReneMark size={16} tone="current" />
          </span>
        </Cell>
        <Cell label="tone current, 32 px">
          <span className="text-muted-foreground">
            <ReneMark size={32} tone="current" />
          </span>
        </Cell>
      </Row>
      <Row title="Hero entrance (once, ~2.7 s)">
        <div id="hero" className="rounded-xl border px-16 py-10">
          <ReneHero name="René" tagline="le copilote des Product Owners de Cadenza" size={96} />
        </div>
      </Row>
    </main>
  );
}
