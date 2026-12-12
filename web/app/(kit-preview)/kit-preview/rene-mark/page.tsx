import type { Metadata } from "next";
import type { ReactNode } from "react";
import { ReneMark, type ReneMotion } from "@/components/kit/rene-mark";
import { IntroCell, LauncherCell, SentCell, StopCell } from "./live";

export const metadata: Metadata = { title: "René's mark · kit preview", robots: { index: false } };

const SIZES = [12, 16, 20, 24, 32, 64];
const LOOPED: readonly Exclude<ReneMotion, "rest">[] = ["working", "waiting"];

function Row({ title, note, children }: { title: string; note?: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-xs font-medium tracking-wide text-muted-foreground uppercase">{title}</h2>
      {note && <p className="max-w-2xl text-xs text-muted-foreground">{note}</p>}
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
 * René's mark and the owner's sealed motion set (2026-12-12; the ids are the designer's, variants.json), in English:
 * the eight from 24 px and the four below; working and waiting (`waiting-b` on the eight, the wave on the four); the
 * main intro (`intro-relay`, the sign-in) and the secondary one (`intro-turn`, an empty new chat); the sent pulse; the
 * launcher's hover; a loop's clean stop. The page the motion check films.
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
      {LOOPED.map((motion) => (
        <Row
          key={motion}
          title={`Motion: ${motion}`}
          note="The eight: waiting-b (ease + stagger, 3.6 s a turn). The four: the slow wave (2 s a turn)."
        >
          {[12, 16, 40, 128].map((size) => (
            <Cell key={size} label={`${size} px`} id={`${motion}-${size}`}>
              <ReneMark size={size} motion={motion} />
            </Cell>
          ))}
        </Row>
      ))}
      <Row title="Stop" note="Back to rest, every petal finishes the cycle it is in, then the mark rests: nothing snaps.">
        <StopCell />
      </Row>
      <Row title="Intros (once)" note="intro-relay: the sign-in, 88 px there. intro-turn: an empty new chat, 40 px.">
        <IntroCell id="intro-relay" intro="relay" size={88} />
        <IntroCell id="intro-turn" intro="turn" size={40} />
      </Row>
      <Row title="Sent and the launcher">
        <SentCell />
        <LauncherCell>
          <span lang="fr">Demander à René</span>
        </LauncherCell>
      </Row>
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
    </main>
  );
}
