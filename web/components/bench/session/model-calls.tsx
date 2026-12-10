"use client";

/**
 * A turn's model calls, as the run's call log recorded them (the bench's own shape: any target's run): each call
 * folded to its node, model, seconds and tokens; unfolded, the instructions it sent (stored once per text, by sha),
 * its messages and the response or the error. A run that is gone, or never started, says so.
 */
import type { RunCalls } from "../api";
import { BENCH } from "../dictionary";

const W = BENCH.session.panel;
const PRE = "max-h-60 overflow-auto rounded bg-muted p-2 text-[11px] whitespace-pre-wrap";

export function ModelCalls({ run, prompts }: { run: RunCalls | null; prompts: Record<string, string> }) {
  return (
    <section aria-label={W.calls} className="space-y-1">
      <p className="text-[10px] tracking-wide text-muted-foreground uppercase">{W.calls}</p>
      {run === null ? (
        <p className="text-xs text-muted-foreground">{W.noRun}</p>
      ) : run.erased ? (
        <p className="text-xs text-muted-foreground">{W.erased}</p>
      ) : (
        <ol className="space-y-1">
          {run.calls.map((c) => (
            <li key={c.seq}>
              <details className="text-xs">
                <summary className="cursor-pointer">
                  <span className="font-mono">{W.call(c.seq, c.node)}</span>
                  {c.model && <span className="ml-1.5 font-mono text-muted-foreground">{c.model}</span>}
                  <span className="ml-1.5 text-muted-foreground tabular-nums">{W.callFacts(c.seconds, c.input_tokens, c.output_tokens)}</span>
                  {c.error && <span className="ml-1.5 text-bad">{W.error}</span>}
                </summary>
                <div className="mt-1 space-y-1">
                  {c.system_sha && prompts[c.system_sha] && (
                    <Block label={W.prompt} text={prompts[c.system_sha]} />
                  )}
                  {c.messages.length > 0 && (
                    <Block label={W.messages} text={c.messages.map((m) => `[${m.role ?? "?"}] ${m.content ?? ""}`).join("\n\n")} />
                  )}
                  {c.response && <Block label={W.response} text={c.response} />}
                  {c.error && <Block label={W.error} text={c.error} />}
                </div>
              </details>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

function Block({ label, text }: { label: string; text: string }) {
  return (
    <div>
      <p className="text-[10px] text-muted-foreground">{label}</p>
      <pre lang="fr" className={PRE}>
        {text}
      </pre>
    </div>
  );
}
