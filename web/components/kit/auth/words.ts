/**
 * The sign-in's words (the auth kit, project-neutral): every string the screen shows, in one typed object the host
 * fills from its own dictionaries (one section of a product dictionary per language). `SIGN_IN_WORDS_EN` is the kit's plain
 * English, for a host with one language and for the kit's preview; it names no product.
 */
export type SignInWords = {
  /** The form's accessible name (« Sign in »). */
  form: string;
  username: string;
  password: string;
  /** The password field's toggle (an eye icon): what it does, for a screen reader and as its hover title. */
  showLabel: string;
  hideLabel: string;
  forgot: string;
  /** What « forgot » says when the host gives no link: one line in the live line, no flow, no e-mail. */
  forgotLine: string;
  submit: string;
  submitting: string;
  /** After a refused try: the credentials did not match (which one is never said). */
  invalid: string;
  /** After too many tries: the gate makes the person wait. */
  locked: string;
  /** Arriving after a session expired: the notice's title and its line (with where the person was going, when known). */
  expired: { title: string; line: string; lineTo: (path: string) => string };
  /** Arriving after signing out. */
  signedOut: { title: string; line: string };
  /** Signed in, but this account may not use the product: who they are, why, and the way out. */
  denied: { title: string; as: string; line: string; signOut: string };
};

export const SIGN_IN_WORDS_EN: SignInWords = {
  form: "Sign in",
  username: "Username or email",
  password: "Password",
  showLabel: "Show the password",
  hideLabel: "Hide the password",
  forgot: "Forgot password?",
  forgotLine: "Ask your administrator for a new password.",
  submit: "Sign in",
  submitting: "Signing in…",
  invalid: "Wrong username or password.",
  locked: "Too many tries. Try again in a few minutes.",
  expired: {
    title: "Your session has expired.",
    line: "Sign in again to pick up where you were.",
    lineTo: (path) => `Sign in again to go back to ${path}.`,
  },
  signedOut: { title: "You are signed out.", line: "Sign in again whenever you like." },
  denied: {
    title: "Access denied",
    as: "You are signed in as",
    line: "This account has no access here. Ask an administrator for access.",
    signOut: "Sign out",
  },
};
