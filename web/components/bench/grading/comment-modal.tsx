"use client";

import { useState } from "react";
import { Field, TEXTAREA } from "@/components/kit/console/fields";
import { ConsoleModal } from "@/components/kit/console/modal";
import { cn } from "@/lib/utils";
import { BENCH } from "../dictionary";

const W = BENCH.grading;

/**
 * The comment on one answer, edited in the console's `sm` modal (owner, round 9 of 2026-12-11: edits go in our
 * modals). « Save comment » hands it to the answer's grading (`useGrading`), which sends grade and comment together;
 * where that save stands shows beside the faces, in the panel.
 */
export function CommentModal({
  label,
  value,
  onSave,
  onClose,
}: {
  /** Whose answer: « Chat A's answer to q03 ». */
  label: string;
  value: string;
  onSave: (comment: string) => void;
  onClose: () => void;
}) {
  const [draft, setDraft] = useState(value);
  return (
    <ConsoleModal
      open
      size="sm"
      onOpenChange={(open) => !open && onClose()}
      title={W.commentTitle}
      lead={label}
      primary={{
        label: W.commentSave,
        blocked: draft.trim() === value.trim() ? W.commentUnchanged : null,
        onSubmit: () => {
          onSave(draft);
          onClose();
        },
      }}
    >
      <Field label={W.commentLabel}>
        {(control) => (
          <textarea
            {...control}
            lang="fr"
            rows={3}
            maxLength={2000}
            data-autofocus
            placeholder={W.comment}
            className={cn(TEXTAREA, "font-sans text-sm md:text-sm")}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
          />
        )}
      </Field>
    </ConsoleModal>
  );
}
