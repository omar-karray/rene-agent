---
title: "Stories"
description: "How René drafts user stories, how the PO reviews, approves and sends them to Plane, and what to do when sending fails."
sidebar:
  order: 120
---

<!-- to write: opening paragraph: what this page answers and who it is for (PO) -->

## The tabs

<!-- to write: « À valider », « À renvoyer », « Envoyées », « Rejetées », « Toutes » -->

## Drafting one story

<!-- to write: from a request; progress steps -->

## Drafting the first five

<!-- to write: which requests are skipped and why -->

## Reading a draft

<!-- to write: fields, basis (evidence), checks -->

## The checks

<!-- to write: INVEST verdicts, revisions; link to the method page -->

## The decision

<!-- to write: approve, reject, regenerate; approval is the only door to Plane; Mermaid flowchart LR -->

## The Plane preview

<!-- to write: what is sent -->

## When sending fails

<!-- to write: « À renvoyer », retry -->

## Statuses

<!-- to write: every status and its meaning -->

## Related

<!-- to write: links to the neighbouring pages, one line each -->

## Existing text (to rework)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

« Stories » turns a ranked request into a user story the team can build. Its subtitle is the whole contract:
« Rédigées par René à partir d'une demande, vérifiées INVEST et estimées. Relisez, corrigez les mots, validez : rien
ne part dans Plane sans votre validation. » (*Drafted by René from a request, checked against INVEST and estimated.
Review, fix the words, approve: nothing goes to Plane without your approval.*)

<figure class="diagram">

```mermaid
flowchart TD
  accTitle: A story from draft to Plane
  accDescr: René drafts a story from a request and its feedback. René critiques it against the six INVEST criteria; a story with a KO criterion is revised, 2 times at most, then estimated in points against reference stories. The story then waits for the PO. The PO edits the words and approves, and only then is one work item created in Plane; or the PO asks for another draft, which goes through the same checks; or rejects it, and nothing leaves René.
  request[A feature request<br/>and its feedback]
  draft[René drafts the story]
  critique[René critiques it<br/>six INVEST criteria]
  revise[René revises it<br/>2 times at most]
  estimate[René estimates it<br/>against reference stories]
  review[The PO reviews<br/>edits the words]
  plane[One work item<br/>in Plane]
  rejected[Rejected<br/>nothing sent]
  request --> draft --> critique
  critique -- a KO criterion --> revise --> critique
  critique -- passed, or revisions used up --> estimate --> review
  review -- approves --> plane
  review -- rejects --> rejected
  review -- regenerates --> draft
  class request,rejected src
  class draft,critique,revise,estimate step
  class review po
  class plane ext
```

<figcaption>René drafts, checks and estimates; the story then waits, and only the PO's approval writes to Plane.</figcaption>
</figure>

#### The list

The stories sit in four tabs, one per question the PO asks: « En attente » (*Waiting*), « Envoyées » (*Sent*),
« Rejetées » (*Rejected*), « Toutes » (*All*). Each row shows the story, its request, its status, its points and its
INVEST verdict: « validée » (*passed*), « à revoir » (*to revisit*) or « — » when there is none. Opening the screen
lands on what needs a decision: the newest story waiting, in « En attente ».

#### Having a story drafted

« Nouvelle story » (*New story*): pick a request in « Choisir une demande… » (*Pick a request…*), then « Rédiger la
story » (*Draft the story*). A bug is listed but cannot be picked (« bug, en triage : pas de story », *bug, in triage:
no story*): a bug goes to severity triage, never into a user story.

The hint says what happens next and what does not: « Rédaction, critique INVEST, révision si besoin, estimation : 3 à
7 appels au modèle, environ une minute. Rien n'est écrit dans Plane à cette étape. » (*Drafting, INVEST critique,
revision if needed, estimate: 3 to 7 model calls, about a minute. Nothing is written to Plane at this step.*) While
it runs, a note names the steps and counts the seconds, and the story opens as soon as it is ready.

Two shortcuts lead here too: « Rédiger la story » in a request's side panel opens this screen with the request
picked (drafting starts when the PO launches it), and René can draft one from the chat when the PO asks
([René, the assistant](/assistant/#drafting-a-story-from-the-chat)).

#### The open story

Under the list, the open story: its [chain](/app/reading-a-screen/#the-chain), « Story #n », its status (« Brouillon :
attend votre décision », *Draft: waiting for your decision*), and a link to its request. The words are René's until
the PO changes them: a chip names the model and the run, with « Brouillon écrit par le modèle : relisez-le et
corrigez-le avant de valider. » (*Draft written by the model: read it and correct it before approving.*)

##### The words, editable

- « Titre » (*Title*).
- The sentence: « En tant que » … « je veux » … « afin que » … (*As a … I want … so that …*).
- « Critères d'acceptation » (*Acceptance criteria*), each « Étant donné » … « quand » … « alors » … (*Given … when …
  then …*), 2 to 6 of them; « Ajouter un critère » (*Add a criterion*) and « Retirer » (*Remove*).
- « Hors périmètre » (*Out of scope*), « Dépendances » (*Dependencies*), « Questions ouvertes » (*Open questions*).

The persona and the evidence are shown, never edited: « La persona et les preuves ne se modifient pas : vous corrigez
les mots, pas les preuves. » (*The persona and the evidence cannot be edited: you edit the words, not the proof.*) Once
the PO changes anything, the screen says « Modifiée : vos corrections partiront avec la validation. »

##### The checks

Beside the words, « Contrôles » (*Checks*): « Ce que l'agent a vérifié avant de vous soumettre la story. » (*What the
agent checked before submitting the story to you.*)

- **INVEST.** The six criteria as letters, I N V E S T (« Indépendante », « Négociable », « Porteuse de valeur »,
  « Estimable », « Assez petite », « Testable »), each OK, Fragile or KO with René's reason and, when needed, a « Piste : »
  (*Fix:*). The verdict is code's: « Validée = aucun critère KO. Un critère fragile vous est signalé avec une piste,
  sans révision. » (*Passed = no KO criterion. A fragile criterion is flagged to you with a fix, not revised.*) It
  reads « Validée sans révision », « Validée après 1 révision », or « Pas validée… » when a criterion is still KO
  after the revisions. [The INVEST rule](/app/method/#the-invest-critique).
- **« Estimation ».** Points on the Fibonacci scale, « relative aux stories de référence » (*relative to the reference
  stories*): a table says for each reference story whether this one is « plus petite que », « comparable à » or
  « plus grosse que » it, with its points; then « Ce qui fait le coût » (*What drives the cost*): interface, server,
  data, integration, unknowns. Above 13 points, « Plus de 13 points : découpage suggéré » (*Over 13 points: suggested
  split*). Code checks that the comparisons hold with the points before the estimate is accepted.
  [The estimation rule](/app/method/#relative-estimation).
- **« Preuves »** (*Evidence*): the customer feedback behind the story, each « #id » opening the message. « Cliquez
  pour lire. »

After the PO edits the words, the checks say they describe René's text: « Critiquée avant vos modifications »,
« Estimée avant vos modifications ». A check that failed does not block the story: it reaches the PO without that aid
and says so (« La critique INVEST a échoué : la story vous arrive sans verdict. »).

#### The decision

Three buttons, only while the story waits:

| Button | What happens |
|---|---|
| « Valider et envoyer dans Plane » (*Approve and send to Plane*) | The story, with the PO's edits, becomes one work item in Plane. The screen then shows « Envoyée dans Plane : CAD-… », a link to the item, and the key of the Markdown copy kept in storage (« Copie exportée : »). |
| « Régénérer » (*Regenerate*) | René drafts again from the same request; the new draft goes through the same checks and waits again. |
| « Rejeter » (*Reject*) | « Story rejetée : rien n'a été envoyé dans Plane. » (*Story rejected: nothing was sent to Plane.*) |

A story is decided once. A second decision, from another tab or from the chat, is refused: « Cette story n'attend plus
de décision : elle a déjà été validée, rejetée ou envoyée. »

#### Underneath

- **The pause is real.** After the estimate, René's story workflow stops on a LangGraph `interrupt()` and waits for
  the PO's answer. Nothing before it writes to Plane, and it is the only path to Plane: no other screen and no tool of
  the assistant can create a work item. The paused story is saved in the database, so it survives a restart.
  [Approval before Plane](/app/method/#approval-before-plane).
- **One story, one work item.** The work item carries the story's own id as its external id; a push that runs twice
  finds the item it already created instead of making a second one. Its description carries the estimate and names
  the feedback ids behind the story.
- **The PO's edits, not the proof.** On approval, the evidence ids stay as code set them and the persona is checked.
  When the PO changed the words, the verdict and the estimate are marked as describing René's text; the points stay,
  and the PO can adjust the request's Effort in [Prioritization](/app/prioritization/#correcting-the-ranking).
- **An estimated story feeds the ranking.** Once a request has an estimated story, its points replace René's T-shirt
  size as the request's Effort.
