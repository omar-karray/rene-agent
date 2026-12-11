"use client";

import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { useCanAct } from "@/app/console/_components/can-act";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { llmApi } from "./api";
import { ErrorLine, FIELD, FIELD_WIDTH, useRefreshCatalog, WriteButton } from "./parts";
import { COMMON, KEY_FIELD as W } from "./words";

/**
 * « Replace key » of a console provider (`PUT …/key`): a password field, cleared the moment it is sent. The key goes in
 * the request body only; the mutation holds no variables, so it never sits in the query cache either.
 */
export function KeyField({ providerId, onDone }: { providerId: string; onDone: () => void }) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const [key, setKey] = useState("");
  const save = useMutation({
    mutationFn: () => {
      const sent = key;
      setKey("");
      return llmApi.setKey(providerId, sent);
    },
    onSuccess: onDone,
    onSettled: refresh,
  });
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
          aria-label={W.label(providerId)}
          placeholder={W.placeholder}
          value={key}
          onChange={(e) => setKey(e.target.value)}
          className={`${FIELD} ${FIELD_WIDTH}`}
        />
        <WriteButton canAct={canAct} type="submit" disabled={!key || save.isPending}>
          {save.isPending ? COMMON.saving : W.save}
        </WriteButton>
        <Button
          size="sm"
          variant="ghost"
          type="button"
          onClick={() => {
            setKey("");
            onDone();
          }}
        >
          {COMMON.cancel}
        </Button>
      </div>
      <p className="text-[11px] text-muted-foreground">{W.sealed}</p>
      <ErrorLine error={save.error} />
    </form>
  );
}
