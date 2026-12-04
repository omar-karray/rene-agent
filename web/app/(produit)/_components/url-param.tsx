"use client";

import { Suspense, useEffect, useRef } from "react";
import { useSearchParams } from "next/navigation";

/**
 * Calls `onId` with a numeric query parameter when the page opens with it or it changes (`/stories?story=12`, the
 * assistant's links). Renders nothing; its own Suspense boundary keeps the page around it prerendered.
 */
export function OnUrlId({ name, onId }: { name: string; onId: (id: number) => void }) {
  return (
    <Suspense fallback={null}>
      <Reader name={name} onId={onId} />
    </Suspense>
  );
}

function Reader({ name, onId }: { name: string; onId: (id: number) => void }) {
  const value = useSearchParams().get(name);
  const onIdRef = useRef(onId);
  useEffect(() => {
    onIdRef.current = onId;
  });
  useEffect(() => {
    if (value !== null && /^\d+$/.test(value)) onIdRef.current(Number(value));
  }, [value]);
  return null;
}
