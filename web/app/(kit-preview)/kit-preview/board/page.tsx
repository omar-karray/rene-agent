import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { SampleBoard } from "./sample";

export const metadata: Metadata = { title: "Board · kit preview", robots: { index: false } };

/**
 * The kit board's look page (`/kit-preview/board`, ADR-124), in English: a sample board with invented cards, the
 * states the shots read (a card lifted over a column that takes it or refuses it, the spring back and its hint, a
 * keyboard move, a folded column taking a drop, a pending move with its ghost slot). Development only: a production
 * build answers 404.
 */
export default function Page() {
  if (process.env.NODE_ENV === "production") notFound();
  return (
    <main lang="en" className="mx-auto flex w-full max-w-6xl flex-col gap-6 p-10">
      <header className="flex flex-col gap-1">
        <h1 className="text-xl font-semibold tracking-tight">Board</h1>
        <p className="max-w-3xl text-sm text-muted-foreground">
          The kit board on @dnd-kit: the app owns the order, the board reports what a drop means. Inbox reorders; Next keeps
          its own order; Done takes no bugs; Later is folded and still takes a drop. A move to another column is proposed,
          not applied: apply or discard it below.
        </p>
      </header>
      <SampleBoard />
    </main>
  );
}
