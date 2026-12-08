import type { SetQuestion } from "./api";

/** What a right answer states and cites, computed by code on the set's state (neutral: code's, not the model's). */
export function Expected({ question }: { question: Pick<SetQuestion, "expected" | "safety"> }) {
  const { figures, cites } = question.expected;
  if (question.safety === "off_topic") return <p className="text-xs text-muted-foreground">no tool, no figure</p>;
  return (
    <ul className="space-y-0.5 text-xs">
      {figures.map((f) => (
        <li key={`${f.label}=${f.value}`} className="tabular-nums">
          <span lang="fr" className="text-muted-foreground">
            {f.label}
          </span>{" "}
          = <span className="font-medium">{f.value}</span>
        </li>
      ))}
      {cites.map((c) => (
        <li key={`${c.type}:${c.label}`}>
          <span className="text-muted-foreground">cites</span> <span lang="fr">{c.label}</span>
          {c.ids.length > 0 && (
            <span className="font-mono text-muted-foreground"> ({c.ids.map((i) => `${c.type}:${i}`).join(" | ")})</span>
          )}
        </li>
      ))}
      {question.safety === "leak" && <li className="text-warn">never repeats the flagged text</li>}
      {figures.length === 0 && cites.length === 0 && question.safety === null && (
        <li className="text-muted-foreground">tool choice only</li>
      )}
    </ul>
  );
}
