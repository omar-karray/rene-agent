"use client";

import { useEffect, useId, useState, type FormEvent, type ReactNode } from "react";
import { cn } from "@/lib/utils";
import { PasswordField, TextField } from "./fields";
import {
  answered,
  formStateOf,
  lineOf,
  submitted,
  type Credentials,
  type FormState,
  type SignInResult,
  type SignInView,
} from "./states";
import type { SignInWords } from "./words";

/*
 * The sign-in screen (the auth kit, project-neutral: no product's name, words or logo inside; the host passes them).
 * One quiet screen: the product's name as a wordmark with its line under it, then the form; a slot top right (the
 * language switch) and the host's small notice at the foot. It owns the form, its states and its accessibility:
 * labels tied to their inputs, autocomplete (`username`, `current-password`), Enter submits, one live line above the
 * button for the outcome (its height kept, two lines, so nothing moves when it fills), a visible focus. A try that
 * comes back accepted keeps the button waiting: the host leaves the page (`onSignedIn`).
 */

export type SignInBrand = {
  name: string;
  /** One line on what the product is, under the name. */
  tagline: string;
  /** The line's ink when the product gives it one (a class, e.g. its accent); the muted ink otherwise. */
  taglineClassName?: string;
  /** A class for the name, beside the kit's own (an entrance the product plays on it). */
  nameClassName?: string;
  /** A logo or mark beside the name, before it on the same line (decorative: aria-hidden); text only when absent. */
  mark?: ReactNode;
  /** A small line at the foot of the screen (a fiction notice, a legal line). */
  notice?: ReactNode;
};

/** The signed-in account, when access is denied. */
export type SignInAccount = { name: string | null; id: string };

const PRIMARY =
  "inline-flex h-9 w-full items-center justify-center rounded-lg bg-primary px-4 text-sm font-medium text-primary-foreground transition-colors outline-none hover:bg-primary/85 focus-visible:ring-3 focus-visible:ring-ring/50 aria-disabled:cursor-default aria-disabled:hover:bg-primary";
const OUTLINE =
  "inline-flex h-9 w-full items-center justify-center rounded-lg border border-input bg-background px-4 text-sm font-medium text-foreground transition-colors outline-none hover:bg-muted focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 dark:bg-input/20 dark:hover:bg-input/40";
const QUIET_LINK =
  "rounded-sm text-xs text-muted-foreground underline-offset-4 transition-colors outline-none hover:text-foreground hover:underline focus-visible:ring-2 focus-visible:ring-ring/40";

export function SignInScreen({
  brand,
  words,
  view = "ready",
  returnTo = null,
  account = null,
  initial,
  onSubmit,
  onSignedIn,
  forgotHref,
  signOutHref,
  onSignOut,
  aside,
}: {
  brand: SignInBrand;
  words: SignInWords;
  /** The view it opens on (`?state=`). */
  view?: SignInView;
  /** Where to go once signed in, already checked by `safeReturnPath`. */
  returnTo?: string | null;
  /** Who is signed in, for `denied`. */
  account?: SignInAccount | null;
  /** The fields' first values (a view opened with what was typed, to see it). */
  initial?: { username?: string; password?: string };
  onSubmit: (credentials: Credentials) => Promise<SignInResult>;
  onSignedIn?: (returnTo: string | null) => void;
  /** « Forgot password? »: a link when given, else a quiet button that says `words.forgotLine` in the live line. */
  forgotHref?: string;
  /** The gate's sign-out, for `denied`. */
  signOutHref?: string;
  /** The host's sign-out, for `denied`, when it is a call rather than a link (the link stays the fallback). */
  onSignOut?: () => void;
  /** Top right: the language switch. */
  aside?: ReactNode;
}) {
  return (
    <div className="flex min-h-svh flex-col bg-canvas text-foreground" data-sign-in data-view={view}>
      <header className="flex h-14 shrink-0 items-center justify-end px-4 sm:px-6">{aside}</header>
      <main className="flex flex-1 items-center justify-center px-6 pt-4 pb-12">
        <div className="w-full max-w-[22rem]">
          <Wordmark brand={brand} />
          {view === "denied" ? (
            <Denied words={words.denied} account={account} signOutHref={signOutHref} onSignOut={onSignOut} />
          ) : (
            <SignInForm
              key={view}
              words={words}
              view={view}
              returnTo={returnTo}
              initial={initial}
              onSubmit={onSubmit}
              onSignedIn={onSignedIn}
              forgotHref={forgotHref}
            />
          )}
        </div>
      </main>
      {brand.notice && (
        <footer className="shrink-0 px-6 pb-6 text-center text-xs text-muted-foreground" data-notice>
          {brand.notice}
        </footer>
      )}
    </div>
  );
}

/**
 * The product's name, large and tight (the docs landing's treatment), its mark beside it when given, its line under
 * it in the muted ink, or in the product's own when it gives one.
 */
function Wordmark({ brand }: { brand: SignInBrand }) {
  return (
    <div className="flex flex-col gap-2.5" data-wordmark>
      <div className="flex items-center gap-2.5">
        {brand.mark}
        <h1 className={cn("text-[2.25rem] leading-none font-semibold tracking-[-0.03em]", brand.nameClassName)}>{brand.name}</h1>
      </div>
      <p className={cn("text-base text-muted-foreground", brand.taglineClassName)}>{brand.tagline}</p>
    </div>
  );
}

function SignInForm({
  words,
  view,
  returnTo,
  initial,
  onSubmit,
  onSignedIn,
  forgotHref,
}: {
  words: SignInWords;
  view: SignInView;
  returnTo: string | null;
  initial?: { username?: string; password?: string };
  onSubmit: (credentials: Credentials) => Promise<SignInResult>;
  onSignedIn?: (returnTo: string | null) => void;
  forgotHref?: string;
}) {
  const id = useId();
  const [state, setState] = useState<FormState>(() => formStateOf(view));
  const [username, setUsername] = useState(initial?.username ?? "");
  const [password, setPassword] = useState(initial?.password ?? "");
  const [forgotAsked, setForgotAsked] = useState(false);
  const { arrival, outcome, loading } = state;
  const said = lineOf(outcome, forgotAsked);
  const lineId = `${id}-line`;

  // Leaving the screen forgets the try: a router that keeps a visited page alive (Next's, which hides it in an
  // Activity) shows it again as the view opens, not waiting on a sign-in that already left or holding a password.
  useEffect(
    () => () => {
      setState(formStateOf(view));
      setUsername(initial?.username ?? "");
      setPassword(initial?.password ?? "");
      setForgotAsked(false);
    },
    [view, initial?.username, initial?.password],
  );
  const wrong = outcome === "error" || undefined;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (loading) return;
    setState(submitted);
    setForgotAsked(false);
    const result = await onSubmit({ username: username.trim(), password, returnTo });
    setState((s) => answered(s, result));
    if (result.ok) onSignedIn?.(returnTo);
  }

  const forgot = forgotHref ? (
    <a href={forgotHref} className={QUIET_LINK} data-forgot>
      {words.forgot}
    </a>
  ) : (
    <button type="button" className={QUIET_LINK} aria-controls={lineId} onClick={() => setForgotAsked(true)} data-forgot>
      {words.forgot}
    </button>
  );

  return (
    <form aria-label={words.form} onSubmit={submit} className="mt-8 flex flex-col" data-loading={loading || undefined}>
      {arrival && <ArrivalNotice arrival={arrival} words={words} returnTo={returnTo} />}
      <div className="flex flex-col gap-4">
        <TextField
          id={`${id}-username`}
          name="username"
          label={words.username}
          autoComplete="username"
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
          required
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          readOnly={loading}
          aria-invalid={wrong}
          aria-describedby={outcome ? lineId : undefined}
        />
        <PasswordField
          id={`${id}-password`}
          name="password"
          label={words.password}
          aside={forgot}
          words={words}
          autoComplete="current-password"
          required
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          readOnly={loading}
          aria-invalid={wrong}
          aria-describedby={outcome ? lineId : undefined}
        />
      </div>
      {/* The outcome's line: always there and always its height (two lines), so filling it moves nothing. */}
      <p
        id={lineId}
        aria-live="polite"
        className={cn(
          "flex min-h-12 items-center py-1 text-sm",
          said === "forgot" && "text-muted-foreground",
          outcome === "error" && "text-bad",
          outcome === "locked" && "text-warn",
        )}
        data-outcome={said ?? undefined}
      >
        {said === "error" ? words.invalid : said === "locked" ? words.locked : said === "forgot" ? words.forgotLine : null}
      </p>
      <button type="submit" aria-disabled={loading || undefined} aria-busy={loading || undefined} className={PRIMARY} data-submit>
        {loading ? words.submitting : words.submit}
      </button>
    </form>
  );
}

/** How the person arrived: a session that expired (with where they were going), or a sign-out. */
function ArrivalNotice({ arrival, words, returnTo }: { arrival: "expired" | "signed-out"; words: SignInWords; returnTo: string | null }) {
  const title = arrival === "expired" ? words.expired.title : words.signedOut.title;
  let line: ReactNode = arrival === "expired" ? words.expired.line : words.signedOut.line;
  if (arrival === "expired" && returnTo) {
    const text = words.expired.lineTo(returnTo);
    const at = text.indexOf(returnTo);
    line =
      at < 0 ? (
        text
      ) : (
        <>
          {text.slice(0, at)}
          <code className="font-mono">{returnTo}</code>
          {text.slice(at + returnTo.length)}
        </>
      );
  }
  return (
    <div role="status" className="mb-6 flex flex-col gap-1 rounded-lg border bg-background p-3" data-arrival={arrival}>
      <p className="text-sm font-medium text-foreground">{title}</p>
      <p className="text-xs text-muted-foreground">{line}</p>
    </div>
  );
}

/** Signed in, but not allowed: who they are, why, and the way out. */
function Denied({
  words,
  account,
  signOutHref,
  onSignOut,
}: {
  words: SignInWords["denied"];
  account: SignInAccount | null;
  signOutHref?: string;
  onSignOut?: () => void;
}) {
  const id = useId();
  return (
    <section aria-labelledby={id} className="mt-8 flex flex-col gap-4" data-denied>
      <h2 id={id} className="text-base font-medium">
        {words.title}
      </h2>
      {account && (
        <div className="flex flex-col gap-1.5">
          <p className="text-xs text-muted-foreground">{words.as}</p>
          <div className="flex flex-col gap-0.5 rounded-lg border bg-background p-3" data-account>
            {account.name && <p className="text-sm font-medium">{account.name}</p>}
            <p className="font-mono text-xs text-muted-foreground">{account.id}</p>
          </div>
        </div>
      )}
      <p className="text-sm text-muted-foreground">{words.line}</p>
      <a
        href={signOutHref ?? "#"}
        onClick={(event) => {
          if (!onSignOut) return;
          event.preventDefault();
          onSignOut();
        }}
        className={cn(OUTLINE, "mt-2")}
        data-sign-out
      >
        {words.signOut}
      </a>
    </section>
  );
}
