// A change done, said by code (rev 2 layer 4b; conversation map §4.1 C, §2.2 D): the line a card applied in the chat
// shows under it, from the proposal's diff, in French and English (lib/i18n/organise-fr.ts, organise-en.ts). The same
// function writes René's « after » line of a change heard from a page (lib/heard.test.ts).
import assert from "node:assert/strict";
import { test } from "node:test";
import type { ChangeDetail, ProposalView } from "./changes.ts";
import { ORGANISE_EN } from "./i18n/organise-en.ts";
import { ORGANISE_FR } from "./i18n/organise-fr.ts";
import { factsOfProposal, organiseLine, undoneLine } from "./organise-lines.ts";

const EMPTY: ChangeDetail = { before: "", after: "", subject: null, source: null, destination: null, need: null, needs: null };
const REQ_34 = { key: "REQ-34", title: "Export PDF" };
const REQ_35 = { key: "REQ-35", title: "Planning en PDF" };
const TH_2 = { key: "TH-2", title: "Exports" };

type Card = Pick<ProposalView, "operation" | "detail" | "applied" | "after" | "target">;
const card = (operation: Card["operation"], detail: Partial<ChangeDetail>, over: Partial<Card> = {}): Card => ({
  operation,
  detail: { ...EMPTY, ...detail },
  applied: null,
  after: "",
  target: { type: "request", id: 34, key: "REQ-34" },
  ...over,
});

const CASES: [string, Card, string, string][] = [
  [
    "rename a request",
    card("rename", {}, { applied: "Exporter en PDF", after: "Exporter en PDF" }),
    "C'est fait : REQ-34 s'appelle maintenant « Exporter en PDF ».",
    "Done: REQ-34 is now called « Exporter en PDF ».",
  ],
  [
    "rename a theme, with the PO's title",
    card("rename", {}, { applied: "Exports et impressions", after: "Exports", target: { type: "theme", id: 2, key: "TH-2" } }),
    "C'est fait : le thème TH-2 s'appelle maintenant « Exports et impressions », avec votre titre.",
    "Done: the theme TH-2 is now called « Exports et impressions », with your title.",
  ],
  [
    "merge two requests",
    card("merge", { subject: REQ_35, destination: REQ_34, needs: 1, total: 3 }),
    "C'est fait : REQ-35 est fusionnée dans REQ-34, qui regroupe maintenant 3 besoins.",
    "Done: REQ-35 is merged into REQ-34, which now holds 3 needs.",
  ],
  [
    "move a request",
    card("move", { subject: REQ_35, destination: TH_2 }),
    "C'est fait : REQ-35 est maintenant dans le thème TH-2 « Exports ».",
    "Done: REQ-35 is now in the theme TH-2 « Exports ».",
  ],
  [
    "« Pas une demande », no choice kept",
    card("delete", { subject: REQ_35, needs: 2 }),
    "C'est fait : REQ-35 n'est plus une demande, et ses 2 besoins sont mis de côté.",
    "Done: REQ-35 is no longer a request, and its 2 needs are set aside.",
  ],
  [
    "delete a request, its needs « plus tard »",
    card("delete", { subject: REQ_35, needs: 2, choice: "later" }),
    "C'est fait : REQ-35 est supprimée ; ses 2 besoins reviendront avec les besoins en attente.",
    "Done: REQ-35 is deleted; its 2 needs will come back with the waiting needs.",
  ],
  [
    "delete a request, its need « sans suite »",
    card("delete", { subject: REQ_35, needs: 1, choice: "excluded" }),
    "C'est fait : REQ-35 est supprimée ; son besoin est classé sans suite.",
    "Done: REQ-35 is deleted; its need is closed with no follow-up.",
  ],
  [
    "put a need in a request",
    card("place", { need: { id: 7, feedback_key: "FB-12", statement: "Imprimer le planning" }, destination: REQ_34 }),
    "C'est fait : le besoin « Imprimer le planning » de FB-12 rejoint REQ-34.",
    "Done: the need « Imprimer le planning » of FB-12 joins REQ-34.",
  ],
  [
    "a new request",
    card("create", { subject: { key: "REQ-40", title: "Rappels SMS" }, needs: 1 }, { applied: "REQ-40" }),
    "C'est fait : la demande REQ-40 est créée, avec 1 besoin.",
    "Done: the request REQ-40 is created, with 1 need.",
  ],
  [
    "a new theme",
    card("create_theme", { subject: { key: "TH-5", title: "Imports" }, requests: 2, members: ["REQ-34", "REQ-35"] }),
    "C'est fait : le thème TH-5 « Imports » est créé, avec REQ-34 et REQ-35.",
    "Done: the theme TH-5 « Imports » is created, with REQ-34 and REQ-35.",
  ],
  [
    "merge two themes",
    card("merge_theme", { subject: { key: "TH-13", title: "Imports" }, destination: TH_2, requests: 1, total: 1 }),
    "C'est fait : TH-13 est fusionné dans TH-2, qui regroupe maintenant 1 demande.",
    "Done: TH-13 is merged into TH-2, which now holds 1 request.",
  ],
  [
    "delete a theme",
    card("delete_theme", { subject: { key: "TH-14", title: "Vide" } }),
    "C'est fait : le thème TH-14 est supprimé.",
    "Done: the theme TH-14 is deleted.",
  ],
  [
    "a priority",
    card("reprioritize", { subject: REQ_34, override_before: {}, override_after: { effort_points: 5, moscow: "should" } }),
    "C'est fait : REQ-34 passe en Should · 5 points.",
    "Done: REQ-34 moves to Should · 5 points.",
  ],
  [
    "a priority taken away",
    card("reprioritize", { subject: REQ_34, override_before: { moscow: "must" }, override_after: {} }),
    "C'est fait : REQ-34 retrouve la priorité calculée par le code.",
    "Done: REQ-34 is back to the priority code computes.",
  ],
];

for (const [name, view, fr, en] of CASES) {
  test(`${name}: its « C'est fait » line in French and English`, () => {
    assert.equal(organiseLine(factsOfProposal(view), ORGANISE_FR), fr);
    assert.equal(organiseLine(factsOfProposal(view), ORGANISE_EN), en);
  });
}

test("a diff that lacks what the line needs, and an operation with no line of its own here: null (the generic line)", () => {
  assert.equal(organiseLine(factsOfProposal(card("merge", { subject: REQ_35 })), ORGANISE_FR), null);
  assert.equal(organiseLine(factsOfProposal(card("edit_need", { subject: REQ_35 })), ORGANISE_FR), null);
  assert.equal(undoneLine(factsOfProposal(card("move", { subject: REQ_35, destination: TH_2 })), ORGANISE_FR), null);
});

test("« Annuler » says what comes back", () => {
  const merged = factsOfProposal(card("merge", { subject: REQ_35, destination: REQ_34, needs: 1 }));
  assert.equal(undoneLine(merged, ORGANISE_FR), "C'est annulé : REQ-35 est de retour, avec son besoin.");
  assert.equal(undoneLine(merged, ORGANISE_EN), "Undone: REQ-35 is back, with its need.");
  const prioritized = factsOfProposal(card("reprioritize", { subject: REQ_34, override_before: {}, override_after: { moscow: "must" } }));
  assert.equal(undoneLine(prioritized, ORGANISE_FR), "C'est annulé : REQ-34 retrouve la priorité calculée par le code.");
});

test("« Ignorer », on any card", () => {
  assert.equal(ORGANISE_FR.ignored, "Entendu, je laisse tout en l'état : rien n'a changé.");
  assert.equal(ORGANISE_EN.ignored, "Understood, I leave everything as it is: nothing changed.");
});
