import Link from "next/link";
import { ApiStatus } from "./_components/api-status";

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col justify-center gap-4 px-8 py-24">
      <h1 className="text-3xl font-semibold tracking-tight text-zinc-900">PO Copilot</h1>
      <p className="text-zinc-600">
        Comprendre les retours clients, arbitrer les priorités, formaliser les user stories.
      </p>
      <ApiStatus />
      <Link
        href="/console"
        className="w-fit text-sm font-medium text-zinc-900 underline underline-offset-4 hover:text-zinc-600"
      >
        Console développeur (architecture, revue du jeu de données, tâches, journal) →
      </Link>
    </main>
  );
}
