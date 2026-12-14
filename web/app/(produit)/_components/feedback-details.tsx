"use client";

import { useId, useState, type ReactNode } from "react";
import { ChevronDown, ChevronRight, ExternalLink } from "lucide-react";
import { ObjectKey } from "@/components/object-key";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatEuros, type Locale } from "@/lib/i18n/locale";
import { formatKey } from "@/lib/keys";
import { needKey } from "@/lib/po-edits";
import type { FeedbackDetail } from "@/lib/product";
import { ChangeHistory } from "./changes";
import { Num } from "./text";

/*
 * « Détails », folded at the panel's foot (B, spec § 1.6): closed, one quiet line says what is inside (« ACC-12 ·
 * business · ARR 38 400 € · source »); open, the account (its name and key, plan, ARR, segment), the language René read
 * it in and the source (« Ouvrir dans l'outil d'origine », then the channel's reference in mono). Code's facts, neutral.
 * Last, the « Historique » of the PO's changes to the feedback and its needs (R5).
 */

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-0.5">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="min-w-0 text-sm break-words">{children}</dd>
    </div>
  );
}

export function FeedbackDetails({ feedback: f, locale, t }: { feedback: FeedbackDetail; locale: Locale; t: Dictionary }) {
  const ft = t.feedback;
  const [open, setOpen] = useState(false);
  const id = useId();
  const Chevron = open ? ChevronDown : ChevronRight;
  const summary = [
    f.account?.id,
    f.account?.plan,
    f.account ? `${ft.arr} ${formatEuros(f.account.arr, locale)}` : null,
    ft.source.toLowerCase(),
  ].filter(Boolean);
  return (
    <section className="flex flex-col gap-3 border-t pt-3">
      <button
        type="button"
        aria-expanded={open}
        aria-controls={id}
        onClick={() => setOpen((v) => !v)}
        className="-mx-1 flex min-w-0 items-center gap-1.5 rounded px-1 text-xs text-muted-foreground outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/50"
      >
        <Chevron aria-hidden className="size-3.5 shrink-0" />
        <span className="font-medium">{ft.details}</span>
        {!open && <Num className="ml-auto min-w-0 truncate text-[11px]">{summary.join(" · ")}</Num>}
      </button>
      {open && (
        <div id={id} className="flex flex-col gap-3 animate-in fade-in-0 duration-150">
          {f.account ? (
            <dl className="grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-3">
              <Fact label={ft.account}>
                {f.account.name} <ObjectKey type="account" label={f.account.id} className="text-xs" />
              </Fact>
              <Fact label={ft.plan}>{f.account.plan}</Fact>
              <Fact label={ft.arr}>
                <Num>{formatEuros(f.account.arr, locale)}</Num>
              </Fact>
              <Fact label={ft.segment}>{t.common.segments[f.account.segment]}</Fact>
              <Fact label={t.feedback.language}>{f.language ? <Num>{f.language}</Num> : "—"}</Fact>
              <Fact label={ft.source}>
                <SourceLink url={f.source.url} t={t} />
              </Fact>
            </dl>
          ) : (
            <>
              <p className="text-sm text-muted-foreground">{ft.noAccount}</p>
              <dl className="grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-3">
                <Fact label={t.feedback.language}>{f.language ? <Num>{f.language}</Num> : "—"}</Fact>
                <Fact label={ft.source}>
                  <SourceLink url={f.source.url} t={t} />
                </Fact>
              </dl>
            </>
          )}
          <Num className="text-[11px] break-all text-muted-foreground">{f.source.ref}</Num>
          {/* The PO's changes to it and to its needs (R5), each with « Annuler » while it can be undone. */}
          <div className="border-t pt-3">
            <ChangeHistory
              targets={[formatKey("feedback", f.id), ...(f.reading?.needs ?? []).map((need) => needKey(need.id))]}
              framed={false}
              quiet
            />
          </div>
        </div>
      )}
    </section>
  );
}

function SourceLink({ url, t }: { url: string | null; t: Dictionary }) {
  const ft = t.feedback;
  if (!url) return <span className="text-xs text-muted-foreground">{ft.sourceUnchecked}</span>;
  return (
    <a
      href={url}
      target="_blank"
      rel="noreferrer"
      className="inline-flex w-fit items-center gap-1 font-medium underline-offset-4 outline-none hover:underline focus-visible:ring-2 focus-visible:ring-ring/50"
    >
      {ft.openSource}
      <ExternalLink className="size-3.5" aria-hidden />
    </a>
  );
}
