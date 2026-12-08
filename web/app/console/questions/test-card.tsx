"use client";

import { useQuery } from "@tanstack/react-query";
import { ObjectKey } from "@/components/object-key";
import { parseKey } from "@/lib/keys";
import { LAYER_LABEL, questionSetsApi, type SetQuestion } from "./api";

/*
 * A question's test card (lane F): what it tests, written by code in the set (neutral: no model wrote it). The layer
 * and the angle, the skill, the tools a good answer calls first in each of René's tool sets (v1, the classic tools; v2,
 * the six, the set file's `six` field), the objects it targets and whether it only makes sense in a conversation, right after another question. So results can later be sorted by
 * what fails. A set written before the cards shows what it holds.
 */

/** The card's fields; `tools` may already hold the planned ones (the workbench's view merges them). */
type Card = Pick<SetQuestion, "layer" | "angle" | "skill" | "tools" | "six" | "targets" | "conversation" | "follows"> & {
  planned?: string[];
};

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <>
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="min-w-0">{children}</dd>
    </>
  );
}

export function TestCard({ card }: { card: Card }) {
  // The skills' words come from the API (`GET …/options`), the generator card's query.
  const options = useQuery({ queryKey: ["question-sets", "options"], queryFn: questionSetsApi.options, staleTime: 60_000 });
  const skill = card.skill === null ? null : (options.data?.skills[card.skill] ?? card.skill);
  const classic = [...card.tools, ...(card.planned ?? [])];
  return (
    <dl className="grid grid-cols-[3.5rem_minmax(0,1fr)] gap-x-2 gap-y-0.5 text-[11px]">
      <Row label="tests">
        {skill ?? "—"} · {LAYER_LABEL[card.layer]} · <span className="font-mono text-muted-foreground">{card.angle}</span>
      </Row>
      <Row label="v1">
        <span className="font-mono">{classic.join(" | ") || "no tool"}</span>
      </Row>
      {card.six.length > 0 && (
        <Row label="v2">
          <span className="font-mono">{card.six.join(" | ")}</span>
        </Row>
      )}
      {card.targets.length > 0 && (
        <Row label="about">
          <span className="flex flex-wrap gap-x-1.5">
            {card.targets.map((t) => {
              const key = parseKey(t);
              return key ? <ObjectKey key={t} type={key.type} label={t} /> : <span key={t} className="font-mono">{t}</span>;
            })}
          </span>
        </Row>
      )}
      <Row label="asked">{card.conversation ? `in a conversation, right after ${card.follows ?? "the question before"}` : "alone or in a conversation"}</Row>
    </dl>
  );
}
