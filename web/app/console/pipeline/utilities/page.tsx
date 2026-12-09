import type { Metadata } from "next";
import { StorageSwitch } from "../../_components/storage-switch";
import { Checks } from "../../runs/checks";
import { StepEvals } from "./step-evals";

export const metadata: Metadata = { title: "Utilities · Console" };

/**
 * The stack's self-checks (TC.9), on a page of their own since TC.23: the console's `make *-check`; the storage switch;
 * and since TC.32 the step evals, launched, followed and compared here (ADR-095).
 */
export default function UtilitiesPage() {
  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <h1 className="text-xl font-semibold tracking-tight">Utilities</h1>
        <p className="text-sm text-muted-foreground">
          The storage backend switch, then the stack&apos;s self-checks: model, connectors, storage, database, knowledge
          index and privacy, each the same Python as its <code className="font-mono">make *-check</code> target. Then the
          step evals: run, history and comparison of each model step&apos;s measure.
        </p>
      </div>
      <StorageSwitch />
      <Checks />
      <StepEvals />
    </div>
  );
}
