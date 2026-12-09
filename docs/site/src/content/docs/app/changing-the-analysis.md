---
title: "Changing the analysis"
description: "How a PO renames, merges, moves or deletes what René found, previews each change and undoes it."
sidebar:
  order: 90
---

<!-- to write: opening paragraph: what this page answers and who it is for (PO) -->

## What you can change

<!-- to write: rename, merge, move, « Pas une demande », place a need -->

## Preview before applying

<!-- to write: the preview dialog -->

## Undo

<!-- to write: from the history; what cannot be undone; Mermaid sequenceDiagram -->

## AI-generated versus PO-written

<!-- to write: how the two are told apart -->

## What a re-analysis keeps

<!-- to write: the PO's decisions survive a reset unless told otherwise -->

## Changing through René

<!-- to write: link to proposals -->

## Related

<!-- to write: links to the neighbouring pages, one line each -->

## Existing text (to rework)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

René groups the needs he reads into requests, and the requests into themes. The PO knows the product better: two
requests that are the same ask, a request in the wrong theme, a message that is not a request at all. These changes
are made on the request's or the theme's page, or in its side panel, and they hold: the next analysis leaves them
alone, and « Reset analysis » keeps them unless asked to forget them.

#### Where the actions are

- **On a request** (its page, or its side panel): « Renommer » (*Rename*) beside the title, and the « Modifier »
  (*Edit*) menu beside its key, with « Fusionner avec… » (*Merge with…*), « Déplacer vers… » (*Move to…*) and
  « Pas une demande » (*Not a request*).
- **On a request's needs**: « Son besoin » / « Ses n besoins » (*Its needs*) lists what the request groups, one need
  per line, René's words with the feedback it was read in. « Placer dans… » (*Place in…*) moves one need to another
  request.
- **On a theme** (its page, or its side panel): each of its requests has the same « Modifier » menu, so a request can
  be merged, moved out or set aside without leaving the theme.

| Action | What it does |
|---|---|
| « Renommer » | The PO's own title replaces René's on every screen; René's stays visible as « titre généré ». |
| « Fusionner avec… » | Pick the other request, then which one is kept (this one, by default). The needs of the other join it; the other request is deleted. |
| « Déplacer vers… » | Pick a theme: the request joins it and stays there. |
| « Pas une demande » | The request is deleted and its needs are set aside: no analysis groups them again. |
| « Placer dans… » | Pick a request: the need joins it and stays there. |

#### Preview, confirm, undo

Nothing changes until the PO confirms. Each dialog first shows « Ce qui changera » (*What will change*), computed by
the API from the rows as they are now; only the confirmation button writes. After a merge or a placement, the
request's evidence and its theme follow its needs at once, computed by code.

Some changes are refused, with the reason, before anything is written:

| Refused when | Why |
|---|---|
| The request that would disappear has a story | A story was drafted from it: merge it the other way, or keep it. |
| The request that would disappear has the PO's priority | The PO set its Impact, Effort or MoSCoW in « Priorisation ». |
| The need is the last one of its request | Merge the two requests instead. |
| The request is already in that theme | Nothing to move. |

Every change lands in the object's « Historique » (*History*) with one line: what moved, from where, to where.
« Annuler » (*Undo*) reverts it by code, with no model call, as long as nothing changed since; undo the newer
changes first. A merged or deleted request comes back with its own key. Opening a request that was merged away says
where it went, « REQ-35 a été fusionnée dans » followed by the request that holds its needs now, with « Annuler »
while it still applies.

#### What a reset keeps

« Reset analysis », in the developer console, clears what René derived so the pipeline can run again. What the PO
shaped stays by default:

- the themes and requests the PO renamed, merged into, moved or placed needs into, with their keys, titles and
  needs, and every request of a theme kept;
- the needs marked « Pas une demande », still set aside;
- the readings of the feedback behind those needs, even when the reset starts from reading;
- the priority the PO set on a request kept.

René's stories, his Plane work items and the agent's scores are always cleared. The reset dialog has one box, off by
default: « Also forget the PO's decisions ». Ticked, the PO's changes are cleared too and the next analysis starts
from the feedback alone. The « Historique » stays either way.
