---
title: "René at work"
description: "What the PO sees while René works: the mark in the menu, live lines in Flux, the side panel strip, draft cards in Requests and Analysis, the plan's Impact cells and stories being drafted."
sidebar:
  order: 25
---

When an analysis, a prioritization or a story run is working, René App shows it where the result will land. Nothing pops up and nothing blocks the screen: the object René is working on carries a small line that says what he is doing, then what he found. This page lists what appears on each screen. The lines are written by code from the run's steps and counts. They say what is done, never a customer's words.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: From a run step to the screens
  accDescr: Each step of a run writes a row in the work log, naming the object it works on. The screens read the log live and show it as a mark in the menu, a line on a Flux row, a strip in the side panel and draft cards in the lists.
  runstep[Run step<br/>on one object]
  log[Work log]
  nav[Mark in the menu]
  row[Line on a Flux row]
  panel[Strip in the side panel]
  cards[Draft cards and cells]
  runstep --> log
  log --> nav
  log --> row
  log --> panel
  log --> cards
  class runstep step
  class log src
  class nav,row,panel,cards src
```

<figcaption>Every step of a run writes to one work log; each screen reads the part that concerns it.</figcaption>
</figure>

## The mark in the menu

While a run works on a page's objects, René's mark moves beside that page's name in the header: « Analyse » for an analysis, « Priorisation » for a prioritization, « Stories » for story drafting. Its tooltip reads « René travaille sur cette page » (René is working on this page). It is the way to find a run from any other screen.

## Flux rows

In « Flux » ([Flux](/app/flux/)), a feedback row shows René's line live.

1. **In the queue**: « en file, 3e sur 12 » (queued, 3rd of 12), when the feedback waits its turn.
2. **At work**: the step in his words, for example « lit le retour » (reads the feedback), « vérifie les citations », « juge les besoins » (judges the needs), « rattache les besoins ». When René judges a need against the documentation, the result is the tag he gave it: « déjà possible » (already possible), « limite connue » (known limit), « déjà livré » (already shipped), « défaut » (defect) or « nouveau » (new), with « documenté » when he cited a page, or « décidé par défaut » when code decided because René's answer was unusable twice.
3. **Done**: what he found, for example « 2 besoins, 1 bug trouvé » (2 needs, 1 bug found), or « aucun besoin »; a message that holds a question, a compliment or no need says so (« une question », « un compliment », « sans besoin »). A feedback that tried to give René instructions shows « consigne suspecte écartée » (suspicious instruction set aside). A quote that could not be verified is dropped and counted (« citation retirée »).

The result stays on the row for about thirty seconds, then the row settles into its usual look.

## The side panel strip

With an object open in [the side panel](/app/side-panel/), a strip under the header says what René is doing to that object: « travaille sur ce retour », « travaille sur cette demande », « travaille sur ce thème » or « travaille sur cette story », then « a fini » (done) when the step ends, or « n'a pas pu finir » (could not finish) with the reason. The reasons are short: « réponse illisible deux fois » (an unreadable answer twice), « interrompu » (interrupted), « déjà tranché entre-temps » (already decided meanwhile), « étape en échec » (step failed), « illisible, non chargé ». A failed step never loses what was already saved.

## Demandes: requests being written

In « Demandes », a request René is writing appears as a draft card before it has an identity. The card carries the step as it happens: « écrit la demande », then « rattache 2 besoins » (attaches 2 needs), then « rapproche du backlog » (matches against the backlog). When the match ends it reads « au backlog : » followed by the work item, or « rien de proche » (nothing close). The card then becomes a normal row.

## Analyse: themes being grouped

In « Analyse », draft theme cards appear while René groups requests: « regroupe les demandes » (groups the requests), then « nomme le thème » (names the theme), with a count that reads « 5 réunies » (5 gathered). When René puts requests into an existing theme the card says « range 3 demandes ici » (puts 3 requests here). Themes that are merged away or deleted fade out.

## Priorisation: the Impact cells

In the plan, the Impact cell of a request René is judging plays « évalue l'impact » (assesses the impact), then shows the result: « impact fort, taille M » (high impact, size M). Code computes the RICE score and the rank once the judgments are in; the live cell only shows René's judgment ([The plan](/app/prioritization/)). René's MoSCoW proposal and his explanation of a rank show the same way (« propose une catégorie MoSCoW », « explique le rang »).

## Stories being drafted

In « Stories », a story being written shows the chain of its steps: « rédige la story » (drafts), « relit la story (INVEST) », « corrige la story » (fixes), « estime la story » (estimates). The result reads « story rédigée », with the number of revisions and the points, and « critères INVEST tenus » (INVEST criteria met) or « à réviser » (to revise).

In « Demandes » and in a request's panel, a story René is writing for that request shows his step on the request's row and on the panel's « Stories » line (« rédige la story »), then the story appears with no reload. [Requests](/app/requests/#the-request-page) describes the line.

## Everything shown is in step

What René writes is not the only thing the screens follow. A change the PO makes on a page, in the side panel or in the chat, a change René makes, and a change from a run or from another person all show everywhere, with no reload: a need placed from the panel is placed on the chat's card and in Flux; the panel's state line follows the feedback's row. The words of a need the PO reworded are searched again at once.

## When a step fails

A step that could not finish shows a red mark and its reason, followed by « rien n'a changé » (nothing changed). The object keeps what it had.

## Related

- [Flux](/app/flux/), [Analysis: themes](/app/analysis/), [Requests](/app/requests/), [The plan](/app/prioritization/) and [Stories](/app/stories/): the screens that show it.
- [Your edits and René's](/app/your-edits/): who wrote the final words.

## Under the hood

The work log and its stream are described on [René live](/core/live/).
