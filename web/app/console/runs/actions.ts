/**
 * The pipeline's actions, in one typed registry (TC.9): the pipeline in order, then the checks. The stage pages'
 * runner draws its cells from it; nothing else lists them. A pipeline action is a background run recorded in the `run`
 * table (its id is also the run's graph name) and followed live; a check is the same Python as its make target, run in
 * copilot-api, answered at once as a pass/fail list.
 *
 * The pipeline reads as René's two inputs, then what is built on them (TU.4 B1.1): Feedback (Seed, Ingest) and
 * Knowledge (the index of the wiki and the docs site), then Reset analysis → Analysis, then Prioritize. Each stage has
 * its page under the console's Pipeline menu (`STAGES`, TC.23, ADR-080); the checks have theirs, Utilities.
 */
import {
  Activity,
  BookCheck,
  Database,
  Download,
  Eraser,
  HardDrive,
  Library,
  ListOrdered,
  Network,
  Play,
  ShieldCheck,
  type LucideIcon,
} from "lucide-react";
import type { ComponentType } from "react";
import { ReneIcon } from "@/components/kit/rene-mark";
import { api, type CheckName, type ResetChoice, type RunStatus } from "../_lib/api";

export type ActionId = "seed" | "ingest" | "reset" | "analyze" | "prioritize" | "knowledge";

export type PipelineAction = {
  id: ActionId;
  label: string;
  blurb: string;
  usesModel: boolean;
  /** Writes over or erases something: the runner asks in a dialog first. */
  confirm: boolean;
  icon: LucideIcon;
  start: (reset: ResetChoice) => Promise<{ run_id: number }>; // only Reset reads its choice
  status: () => Promise<RunStatus>;
  /** The Run button's word, when « Run » says less than the action does. */
  verb?: string;
  /** What runs it, when not a chat model: shown instead of « no model ». */
  engine?: string;
};

export const PIPELINE: readonly PipelineAction[] = [
  {
    id: "seed",
    label: "Seed",
    blurb: "The frozen Cadenza dataset into accounts, storage, Mailpit and Plane, like make seed. A re-run creates 0.",
    usesModel: false,
    confirm: true,
    icon: Database,
    start: () => api.startSeed(),
    status: api.seedStatus,
  },
  {
    id: "ingest",
    label: "Ingest",
    blurb: "The four channels (Mailpit, Plane intake and comments, in-app drops) into the feedback table. A re-run adds 0.",
    usesModel: false,
    confirm: false,
    icon: Download,
    start: () => api.startIngest(),
    status: api.ingestStatus,
  },
  {
    id: "knowledge",
    label: "Knowledge index",
    blurb: "The Cadenza wiki and the docs site, cut into sections; only new or changed ones are embedded, in process. Also refreshed at API start-up.",
    usesModel: false,
    confirm: false,
    icon: Library,
    start: () => api.startKnowledge(),
    status: api.knowledgeStatus,
    verb: "Rebuild",
    engine: "no LLM · EmbeddingGemma, in process",
  },
  {
    id: "reset",
    label: "Reset analysis",
    blurb: "Clear what René derived (themes, requests, scores, stories, his Plane items), keep the feedback, like make reanalyze.",
    usesModel: false,
    confirm: true,
    icon: Eraser,
    start: (reset) => api.startReset(reset),
    status: api.resetStatus,
  },
  {
    id: "analyze",
    label: "Analysis",
    blurb: "Read each new feedback (one call each), embed it, group what no theme holds and name the new groups.",
    usesModel: true,
    confirm: false,
    icon: Play,
    start: () => api.startAnalysis(),
    status: api.analysisStatus,
  },
  {
    id: "prioritize",
    label: "Prioritize",
    blurb: "Assess each request's Impact, score RICE in code, propose MoSCoW and explain the rank (about 3 calls each).",
    usesModel: true,
    confirm: false,
    icon: ListOrdered,
    start: () => api.startPrioritize(),
    status: api.prioritizeStatus,
  },
];
export const PIPELINE_BY_ID = Object.fromEntries(PIPELINE.map((a) => [a.id, a])) as Record<ActionId, PipelineAction>;
export const isPipelineAction = (graph: string | undefined): graph is ActionId =>
  graph !== undefined && graph in PIPELINE_BY_ID;

/**
 * The Pipeline menu's stage pages (TC.23, ADR-080), in pipeline order: each holds its actions (their ids are also the
 * graph names of the runs it lists), the LangGraph graph it draws when the stage runs one (`GET /console/graphs`), and
 * the graph whose latest run it compares with the one before (`GET /console/runs/comparison`).
 */
export type StageId = "ingest" | "knowledge" | "analysis" | "prioritize";
export type Stage = {
  id: StageId;
  label: string; // the page's title and its menu item
  href: string;
  blurb: string;
  actions: readonly ActionId[];
  graph?: string;
  compared?: "analyze" | "prioritize";
};
export const STAGES: readonly Stage[] = [
  {
    id: "ingest",
    label: "Ingest",
    href: "/console/pipeline/ingest",
    blurb: "René's first input: what customers write, from four channels.",
    actions: ["seed", "ingest"],
    graph: "ingest",
  },
  {
    id: "knowledge",
    label: "Knowledge index",
    href: "/console/pipeline/knowledge",
    blurb: "René's second input: what is written down, the Cadenza wiki and the docs site.",
    actions: ["knowledge"],
  },
  {
    id: "analysis",
    label: "Analysis",
    href: "/console/pipeline/analysis",
    blurb: "What René derives from the feedback, disposable and re-runnable: readings, requests and themes.",
    actions: ["reset", "analyze"],
    graph: "analyze",
    compared: "analyze",
  },
  {
    id: "prioritize",
    label: "Prioritize",
    href: "/console/pipeline/prioritize",
    blurb: "What René derives from the requests, disposable and re-runnable: Impact, RICE by code, MoSCoW, the rank.",
    actions: ["prioritize"],
    graph: "prioritize",
    compared: "prioritize",
  },
];
export const STAGE_BY_ID = Object.fromEntries(STAGES.map((s) => [s.id, s])) as Record<StageId, Stage>;
export const UTILITIES_HREF = "/console/pipeline/utilities";

/** The stage page that runs a graph (`seed` → Ingest), if the graph is one of the pipeline's actions. */
export const stageOf = (graph: string | undefined): Stage | undefined =>
  graph === undefined ? undefined : STAGES.find((s) => s.actions.some((a) => a === graph));

/** Where a graph's diagram is drawn: its stage page's Graph tab, else the Runs page's Graphs tab. */
export function graphHref(graph: string): string {
  const stage = STAGES.find((s) => s.graph === graph);
  return stage ? `${stage.href}?tab=graph` : "/console/runs?tab=graphs";
}

export type CheckAction = {
  id: CheckName;
  label: string;
  blurb: string;
  target: string; // the make target running the same code from the host
  usesModel: boolean;
  /** Writes nothing and calls no model: a read-only account may run it too (the API's `READ_ONLY_CHECKS`, ADR-107). */
  readOnly: boolean;
  /** A lucide icon, or René's mark where the check is a model call (sized by the button's icon rules). */
  icon: ComponentType<{ className?: string; "aria-hidden"?: boolean }>;
};

export const CHECKS: readonly CheckAction[] = [
  {
    id: "model",
    label: "Model",
    blurb: "Every provider's health, then one real structured call on the active one (fictional text).",
    target: "llm-check",
    usesModel: true,
    readOnly: false,
    icon: ReneIcon,
  },
  {
    id: "connectors",
    label: "Connectors",
    blurb: "A read-only round of the Plane and Mailpit clients: projects, work items, intake, support mail.",
    target: "connectors-check",
    usesModel: false,
    readOnly: true,
    icon: Network,
  },
  {
    id: "storage",
    label: "Storage",
    blurb: "Both backends' health, then a put, get, list, delete round trip on the active one.",
    target: "storage-check",
    usesModel: false,
    readOnly: false,
    icon: HardDrive,
  },
  {
    id: "database",
    label: "Database",
    blurb: "Schema at head, the embedding model, vectors and the HNSW index, a checkpoint paused and resumed.",
    target: "db-check",
    usesModel: false,
    readOnly: false,
    icon: Activity,
  },
  {
    id: "knowledge",
    label: "Knowledge index",
    blurb: "The wiki and docs site pages read now against the index: stale, missing and orphan sections, one full-text probe.",
    target: "knowledge-check",
    usesModel: false,
    readOnly: true,
    icon: BookCheck,
  },
  {
    id: "privacy",
    label: "Privacy",
    blurb: "Every call logged on Mistral scanned for our people's and customers' names, e-mails, phones and URLs: 0 expected.",
    target: "pii-check",
    usesModel: false,
    readOnly: true,
    icon: ShieldCheck,
  },
];

/** What only make does: the API runs in a container and never drives Docker. */
export const MAKE_ONLY = ["up", "demo-bake", "demo-reset", "docs-deploy", "nuke"] as const;
