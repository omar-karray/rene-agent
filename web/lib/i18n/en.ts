/** English product copy. Typed against the French dictionary: a missing or extra key fails `tsc`. */
import type { Dictionary } from "./fr";

export const en = {
  shell: {
    nav: "Screens",
    soon: "soon",
    console: "Developer console",
    language: "Language",
  },
  screens: {
    insights: {
      label: "Insights",
      summary:
        "The themes that stand out in customer feedback: volume, trend, spike, sentiment and quotes, with direct access to the original feedback.",
    },
    priorisation: {
      label: "Prioritization",
      summary:
        "A RICE, MoSCoW or value/effort ranking, every factor editable, with the rationale and the evidence behind each score.",
    },
    stories: {
      label: "User stories",
      summary: "Review the proposed user story, edit it, then approve and send it to Plane, regenerate it or reject it.",
    },
    reglages: {
      label: "Settings",
      summary: "Choose the model (local, cloud or replay) without a restart, and see the state of every service.",
    },
    etat: {
      label: "System status",
      summary: "The services PO Copilot depends on, checked continuously.",
    },
  },
  home: {
    title: "The Product Owner's AI assistant",
    intro:
      "PO Copilot reads customer feedback from every channel, proposes priorities and drafts user stories. Every proposal keeps its evidence, and nothing is written to Plane without your approval.",
    step: (n: number) => `Step ${n}`,
    steps: {
      comprendre: { title: "Understand", text: "Read emails, tickets and comments, and turn them into quantified themes." },
      arbitrer: { title: "Decide", text: "Rank needs with an explainable score, backed by evidence." },
      formaliser: { title: "Specify", text: "Write the user stories and send them to Plane, once you approve." },
    },
    screens: "Screens",
  },
  comingSoon: {
    eyebrow: "Coming soon",
    notBuilt: "This screen is not built yet.",
    seeStatus: "See the system status",
  },
  badge: {
    text: (value: string) => `Model: ${value}`,
    providers: { local: "Local", mistral: "Mistral", replay: "Replay" },
    apiDown: "API unreachable",
    apiDownTitle: "The PO Copilot API is not responding.",
    pendingTitle: "Checking.",
    recordings: (n: number) => `${n} recording${n === 1 ? "" : "s"}`,
    replayTitle: "Answers are replayed from recordings: no model is called.",
    unknownTitle: "Model state unknown.",
    responds: (model: string) => `${model} is responding.`,
    problems: { unreachable: "unreachable", misconfigured: "misconfigured", model_missing: "model missing" },
  },
  health: {
    title: "System status",
    subtitle: (seconds: number) => `The services PO Copilot depends on, checked automatically every ${seconds} seconds.`,
    overall: {
      ok: { label: "All systems working", description: "Every service is responding normally." },
      degraded: {
        label: "Degraded",
        description: "A service is responding poorly or an optional service is stopped; the essentials still work.",
      },
      down: {
        label: "Unavailable",
        description: "A required service is not responding: PO Copilot cannot work normally.",
      },
      unknown: { label: "Status unknown", description: "The API responds, but without the details of its checks." },
    },
    status: {
      ok: "Operational",
      degraded: "Degraded",
      down: "Down",
      disabled: "Disabled",
      unknown: "Unknown",
    },
    checks: {
      database: "Database",
      storage: "Storage",
      mailpit: "Mail (Mailpit)",
      plane: "Backlog (Plane)",
      llm_local: "Local model (LM Studio)",
      llm_mistral: "Cloud model (Mistral)",
      llm_replay: "Answer replay",
    },
    required: "Required",
    optional: "Optional",
    columns: { service: "Service", status: "Status", latency: "Response time", detail: "Detail" },
    activeModel: "Active model:",
    version: "Version:",
    lastCheck: "Last check:",
    refresh: "Check now",
    unreachable: "Cannot reach the PO Copilot API",
    unreachableHint: "The checks will appear as soon as it responds.",
    technicalDetail: "Technical detail:",
    stale: "The last check failed; the results below are from the previous check.",
    noDetails: "Details unavailable: the API does not yet report its checks service by service.",
  },
} satisfies Dictionary;
