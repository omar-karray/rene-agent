"use client";

import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Input } from "@/components/ui/input";
import { llmApi } from "../../_lib/api";
import { useCanAct } from "../../_components/can-act";
import { ErrorLine, FIELD, useRefreshCatalog, WriteButton } from "../_parts/llm";

/**
 * « Replace key » of a console provider (`PUT …/key`): a password field, cleared the moment it is sent. The key goes in
 * the request body only; the mutation holds no variables, so it never sits in the query cache either.
 */
export function ReplaceKey({ providerId, hasKey }: { providerId: string; hasKey: boolean }) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const [open, setOpen] = useState(false);
  const [key, setKey] = useState("");
  const save = useMutation({
    mutationFn: () => {
      const sent = key;
      setKey("");
      return llmApi.setKey(providerId, sent);
    },
    onSuccess: () => setOpen(false),
    onSettled: refresh,
  });
  if (!open) {
    return (
      <WriteButton canAct={canAct} variant="ghost" onClick={() => setOpen(true)}>
        {hasKey ? "Replace key" : "Set key"}
      </WriteButton>
    );
  }
  return (
    <form
      className="flex w-full flex-col gap-1.5"
      onSubmit={(e) => {
        e.preventDefault();
        if (key) save.mutate();
      }}
    >
      <div className="flex w-full flex-wrap items-center gap-2">
        <Input
          type="password"
          autoComplete="off"
          spellCheck={false}
          aria-label={`New key of ${providerId}`}
          placeholder="New key"
          value={key}
          onChange={(e) => setKey(e.target.value)}
          className={`${FIELD} max-w-64`}
        />
        <WriteButton canAct={canAct} type="submit" disabled={!key || save.isPending}>
          {save.isPending ? "Saving…" : "Save key"}
        </WriteButton>
        <WriteButton
          canAct={canAct}
          variant="ghost"
          type="button"
          onClick={() => {
            setKey("");
            setOpen(false);
          }}
        >
          Cancel
        </WriteButton>
      </div>
      <p className="text-[11px] text-muted-foreground">Sealed with SECRETS_KEY at once; never shown again.</p>
      <ErrorLine error={save.error} />
    </form>
  );
}
