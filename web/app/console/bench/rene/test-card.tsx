"use client";

import type { ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import type { QuestionView } from "@/components/bench/api";
import { SETS_KEY } from "@/components/bench/sets/api";
import { ObjectKey } from "@/components/object-key";
import { parseKey } from "@/lib/keys";
import { reneSetsApi } from "./sets/api";
import { TEST_CARD as W, layerName } from "./sets/words";

/*
 * A question's test card (lane F), René's: what it tests, written by code in the set (neutral: no model wrote it).
 * The skill, the layer and the angle, the tools a good answer calls first, the objects it targets and whether it only
 * makes sense in a conversation, right after another question. So results can later be sorted by what fails. One
 * model per session (ADR-120): the tools are the set's, with no tool set to choose.
 */

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <>
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="min-w-0">{children}</dd>
    </>
  );
}

export function ReneTestCard({ question }: { question: QuestionView }) {
  // The skills' words come from the API (`GET …/options`), the generator card's query.
  const options = useQuery({ queryKey: [...SETS_KEY, "options"], queryFn: reneSetsApi.options, staleTime: 60_000 });
  const skills: Record<string, string> | undefined = options.data?.skills;
  const skill = question.skill === null ? null : (skills?.[question.skill] ?? question.skill);
  return (
    <dl className="grid grid-cols-[3.5rem_minmax(0,1fr)] gap-x-2 gap-y-0.5 text-[11px]">
      <Row label={W.tests}>
        {skill ?? W.none} · {layerName(question.layer)} · <span className="font-mono text-muted-foreground">{question.angle}</span>
      </Row>
      <Row label={W.tools}>
        <span className="font-mono">{question.tools.join(" | ") || W.noTool}</span>
      </Row>
      {question.targets.length > 0 && (
        <Row label={W.about}>
          <span className="flex flex-wrap gap-x-1.5">
            {question.targets.map((t) => {
              const key = parseKey(t);
              return key ? <ObjectKey key={t} type={key.type} label={t} /> : <span key={t} className="font-mono">{t}</span>;
            })}
          </span>
        </Row>
      )}
      <Row label={W.asked}>{question.conversation ? W.inConversation(question.follows) : W.alone}</Row>
    </dl>
  );
}
