/**
 * The Tableau de bord (TT.7, TU.7: tiles, « À traiter », « Qui parle », René's line) and the weekly digest (T8.3),
 * as copilot-api answers them (app/home_routes.py, app/domain/news.py). Every count, window and order is the API's.
 */
import { request } from "./api";
import type { Channel, Segment, Severity } from "./product";

export type AccountCount = { account_id: string; name: string; segment: Segment | null; feedback: number };

export type Arrivals = {
  total: number;
  by_channel: Record<Channel, number>;
  accounts: number;
  top_accounts: AccountCount[];
  unattributed: number;
  /** Flagged as instructions to an AI: a count only, never their text. */
  flagged: number;
  /** Newest first: the evidence, opened in the side sheet. */
  feedback_ids: number[];
};

export type NewTheme = {
  theme_id: number;
  label: string;
  request_id: number | null;
  size: number;
  new_feedback: number;
  first_feedback_at: string;
};

export type Spike = { theme_id: number; label: string; request_id: number | null; recent: number; previous: number };

export type BugNews = {
  request_id: number;
  title: string;
  theme_id: number | null;
  severity: Severity;
  accounts: number;
  first_report: string | null;
  /** First reported since the last visit. */
  new: boolean;
  new_reports: number;
};

/** The database's real clock: shown as is, never compared with the demo clock. */
export type RunStamp = { run_id: number; finished_at: string };

export const STORY_STATUSES = ["pushed", "approved", "draft", "rejected"] as const;
export type StoryCountStatus = (typeof STORY_STATUSES)[number];

/** The last runs' totals: not windowed. */
export type LastRuns = {
  analysis: RunStamp | null;
  themes: number;
  requests: number;
  bugs: number;
  prioritize: RunStamp | null;
  ranked: number;
  stories: Record<StoryCountStatus, number>;
};

export type News = {
  /** The last visit (the demo clock minus 7 days) and the demo clock. */
  since: string;
  until: string;
  arrivals: Arrivals;
  new_themes: NewTheme[];
  spikes: Spike[];
  bugs: BugNews[];
  last_runs: LastRuns;
};

export type DigestSent = {
  to: string;
  subject: string;
  message_id: string;
  since: string;
  until: string;
  mailbox_url: string;
};

export const homeApi = {
  /** What changed since the last visit, on the demo clock. No model call. */
  since: () => request<News>("/home/since"),
  /** Sends the same news as a mail to the PO's fictional address, through Mailpit; 502 when SMTP fails. */
  sendDigest: () => request<DigestSent>("/digest/send", { method: "POST" }),
};
