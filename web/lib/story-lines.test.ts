// René's stories in the chat (lib/story-lines.ts, rev 2 layer 4b): a story card's line, the line while a draft is
// written, René's cards on a story (their line, where they stand, the story an edit sends), each in French and English.
// Typed fixtures as the API sends them (`writes/story.story_line`, `writes/story_cards`), no network.
import assert from "node:assert/strict";
import { test } from "node:test";
import { STORY_LINES_EN } from "./i18n/story-lines-en.ts";
import { STORY_LINES_FR } from "./i18n/story-lines-fr.ts";
import type { UserStory } from "./product";
import {
  appliedText,
  cardState,
  draftingLine,
  editedStory,
  proposedText,
  storyLineOf,
  storyLineText,
  storyProposalOf,
  type StoryNow,
  type StoryProposal,
} from "./story-lines.ts";

const BEFORE: UserStory = {
  title: "Se connecter avec le SSO de l'entreprise",
  persona_id: "dsi",
  as_a: "DSI d'une entreprise cliente",
  i_want: "que mes équipes se connectent avec le SSO",
  so_that: "je gère les accès en un seul endroit",
  acceptance_criteria: [
    { given: "un compte relié au SSO", when: "la personne se connecte", then: "elle entre sans mot de passe" },
    { given: "un compte désactivé", when: "la personne se connecte", then: "l'accès est refusé" },
  ],
  out_of_scope: [],
  dependencies: [],
  open_questions: [],
  evidence_ids: ["102"],
};
const AFTER: UserStory = { ...BEFORE, title: "Se connecter avec le SSO SAML de l'entreprise" };
const LINE = { line: "drafted", story_id: 21, request_id: 12, story: "US-21", request: "REQ-12" };
const EDIT = { kind: "edit", story_id: 21, request_id: 12, line: "…", changed: ["title"], before: BEFORE, after: AFTER };
const now = (story: UserStory, more: Partial<StoryNow> = {}): StoryNow => ({ status: "draft", waiting: true, story, ...more });

test("a story card's line, in French and English", () => {
  const drafted = storyLineOf(LINE)!;
  assert.equal(storyLineText(drafted, STORY_LINES_FR), "La story US-21 est prête : elle attend votre validation.");
  assert.equal(storyLineText(drafted, STORY_LINES_EN), "Story US-21 is ready: it awaits your approval.");
  const another = storyLineOf({ ...LINE, line: "another" })!;
  assert.equal(storyLineText(another, STORY_LINES_FR), "La story US-21 est prête : elle attend votre validation.");
  const waiting = storyLineOf({ ...LINE, line: "waiting" })!;
  assert.equal(
    storyLineText(waiting, STORY_LINES_FR),
    "Une story attend déjà votre validation pour REQ-12 : la voici. Souhaitez-vous plutôt que j'en rédige une autre ?",
  );
  assert.equal(
    storyLineText(waiting, STORY_LINES_EN),
    "A story already awaits your approval for REQ-12: here it is. Would you rather I wrote another one?",
  );
  assert.equal(storyLineOf({ ...LINE, line: "sent" }), null);
  assert.equal(storyLineOf(undefined), null);
});

test("while a draft is written: its request, another one, in French and English", () => {
  assert.equal(draftingLine({ request: 12, autre: false }, STORY_LINES_FR), "Je rédige la story de REQ-12…");
  assert.equal(draftingLine({ request: 12, autre: true }, STORY_LINES_FR), "Je rédige une autre story pour REQ-12…");
  assert.equal(draftingLine({ request: "REQ-12" }, STORY_LINES_EN), "Writing the story for REQ-12…");
  assert.equal(draftingLine({ request: 12, autre: true }, STORY_LINES_EN), "Writing another story for REQ-12…");
  assert.equal(draftingLine({ request: "FB-3" }, STORY_LINES_FR), null);
});

test("René's cards on a story: their line, in French and English", () => {
  const edit = storyProposalOf({ ...EDIT, changed: ["title", "acceptance_criteria"] })!;
  assert.equal(proposedText(edit, STORY_LINES_FR), "En attente de votre décision : modifier la story US-21 (le titre, les critères).");
  assert.equal(proposedText(edit, STORY_LINES_EN), "Awaiting your decision: edit story US-21 (the title, the criteria).");
  const aside = storyProposalOf({ kind: "set_aside", story_id: 21, request_id: 12, line: "…" })!;
  assert.equal(proposedText(aside, STORY_LINES_FR), "En attente de votre décision : laisser la story US-21 de côté.");
  assert.equal(proposedText(aside, STORY_LINES_EN), "Awaiting your decision: set story US-21 aside.");
  // a card a thread kept from before migration 0038 said « reject »: it reads as setting aside
  assert.equal(storyProposalOf({ kind: "reject", story_id: 21, request_id: 12, line: "…" })?.kind, "set_aside");
  const del = storyProposalOf({ kind: "delete", story_id: 21, request_id: 12, line: "…" })!;
  assert.equal(proposedText(del, STORY_LINES_FR), "En attente de votre décision : supprimer la story US-21.");
  assert.equal(proposedText(del, STORY_LINES_EN), "Awaiting your decision: delete story US-21.");
  // an edit without its diff is no card
  assert.equal(storyProposalOf({ ...EDIT, changed: [] }), null);
});

test("the line once applied, and the send's summary, in French and English", () => {
  const edit = storyProposalOf(EDIT)!;
  const del = { ...edit, kind: "delete" } as StoryProposal;
  const aside = { ...edit, kind: "set_aside" } as StoryProposal;
  assert.equal(appliedText(edit, STORY_LINES_FR), "C'est fait : US-21 est modifiée ; elle attend toujours votre validation.");
  assert.equal(appliedText(edit, STORY_LINES_EN), "Done: US-21 is edited; it still awaits your approval.");
  assert.equal(appliedText(aside, STORY_LINES_FR), "C'est fait : US-21 est mise de côté ; elle reste dans Stories, « De côté ».");
  assert.equal(appliedText(aside, STORY_LINES_EN), "Done: US-21 is set aside; it stays in Stories, “Set aside”.");
  assert.equal(
    appliedText(del, STORY_LINES_FR),
    "C'est fait : la story US-21 est supprimée. Vous pouvez la remettre avec « Annuler ».",
  );
  assert.equal(appliedText(del, STORY_LINES_EN), "Done: story US-21 is deleted. You can bring it back with “Undo”.");
  assert.equal(STORY_LINES_FR.restored("US-21"), "C'est annulé : la story US-21 est de retour.");
  assert.equal(STORY_LINES_EN.restored("US-21"), "Undone: story US-21 is back.");
  assert.equal(STORY_LINES_FR.goesWith("US-21", 3), "La story US-21 partira avec ses 3 critères et son estimation.");
  assert.equal(STORY_LINES_EN.goesWith("US-21", 3), "Story US-21 will go with its 3 criteria and its estimate.");
});

test("where a card stands is read from the story now", () => {
  const edit = storyProposalOf(EDIT)!;
  assert.equal(cardState(edit, now(BEFORE)), "waiting");
  assert.equal(cardState(edit, now(AFTER)), "applied");
  assert.equal(cardState(edit, now({ ...BEFORE, title: "Autre titre" })), "stale"); // edited elsewhere meanwhile
  assert.equal(cardState(edit, now(BEFORE, { status: "pushed", waiting: false })), "stale");
  const aside = { ...edit, kind: "set_aside" } as StoryProposal;
  assert.equal(cardState(aside, now(BEFORE)), "waiting");
  assert.equal(cardState(aside, now(BEFORE, { status: "set_aside", waiting: false })), "applied");
  const del = { ...edit, kind: "delete" } as StoryProposal;
  // a story set aside is kept and may still be deleted (the soft-delete rule: never one in Plane)
  assert.equal(cardState(del, now(BEFORE, { status: "set_aside", waiting: false })), "waiting");
  assert.equal(cardState(del, now(BEFORE, { deleted_at: "2026-12-11T10:00:00Z" })), "applied");
  assert.equal(cardState(del, null), "applied");
  assert.equal(cardState(del, now(BEFORE, { status: "pushed", waiting: false })), "stale"); // never on a story in Plane
});

test("an applied edit sends the story as it is, the edit's fields set", () => {
  const edit = storyProposalOf(EDIT)!;
  const current = { ...BEFORE, evidence_needs: [{ key: "BES-3" }] } as unknown as UserStory;
  const sent = editedStory(current, edit);
  assert.equal(sent.title, AFTER.title);
  assert.deepEqual((sent as unknown as { evidence_needs: unknown }).evidence_needs, [{ key: "BES-3" }]);
  assert.deepEqual(sent.acceptance_criteria, BEFORE.acceptance_criteria);
});

test("French and English say the same things", () => {
  const keys = (o: object): string[] =>
    Object.entries(o).flatMap(([k, v]) => (typeof v === "object" ? keys(v).map((s) => `${k}.${s}`) : [k])).sort();
  assert.deepEqual(keys(STORY_LINES_EN), keys(STORY_LINES_FR));
});
