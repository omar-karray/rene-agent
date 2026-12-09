"use client";

import { Suspense, useEffect, useRef } from "react";
import { usePathname, useSearchParams } from "next/navigation";

/**
 * Calls `onId` with a numeric query parameter when the page opens with it or it changes (`/stories?story=12`, the
 * assistant's links). Renders nothing; its own Suspense boundary keeps the page around it prerendered.
 */
export function OnUrlId({ name, onId }: { name: string; onId: (id: number) => void }) {
  return (
    <OnUrlParam
      name={name}
      onValue={(value) => {
        if (value !== null && /^\d+$/.test(value)) onId(Number(value));
      }}
    />
  );
}

/**
 * Calls `onValue` with a query parameter (null when absent) when the page opens and whenever it changes, also when a
 * page kept mounted in the background is shown again (`/demandes?tab=bugs`). Renders nothing, in its own Suspense.
 */
export function OnUrlParam({ name, onValue }: { name: string; onValue: (value: string | null) => void }) {
  return (
    <Suspense fallback={null}>
      <Reader name={name} onValue={onValue} />
    </Suspense>
  );
}

function Reader({ name, onValue }: { name: string; onValue: (value: string | null) => void }) {
  const value = useSearchParams().get(name);
  const onValueRef = useRef(onValue);
  useEffect(() => {
    onValueRef.current = onValue;
  });
  useEffect(() => {
    onValueRef.current(value);
  }, [value]);
  return null;
}

/**
 * Calls `onSearch` with the whole query and the path when the page opens and whenever either changes (back and
 * forward included). Renders nothing, in its own Suspense: the side panel's addresses (feedback-sheet.tsx).
 */
export function OnUrlSearch({ onSearch }: { onSearch: (params: URLSearchParams, pathname: string) => void }) {
  return (
    <Suspense fallback={null}>
      <SearchReader onSearch={onSearch} />
    </Suspense>
  );
}

function SearchReader({ onSearch }: { onSearch: (params: URLSearchParams, pathname: string) => void }) {
  const search = useSearchParams().toString();
  const pathname = usePathname();
  const onSearchRef = useRef(onSearch);
  useEffect(() => {
    onSearchRef.current = onSearch;
  });
  useEffect(() => {
    onSearchRef.current(new URLSearchParams(search), pathname);
  }, [search, pathname]);
  return null;
}

/**
 * Writes one query parameter into the address without a navigation, the others kept; null removes it. The Next.js
 * router follows a native `history.replaceState` whose state is null (`useSearchParams` sees the new value).
 */
export function replaceUrlParam(name: string, value: string | null): void {
  const url = new URL(window.location.href);
  if (value === null) url.searchParams.delete(name);
  else url.searchParams.set(name, value);
  window.history.replaceState(null, "", url);
}
