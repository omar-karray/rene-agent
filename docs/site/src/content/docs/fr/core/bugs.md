---
title: "Fiches de bug"
description: "Le graphe bug_sheet : comment René rédige une fiche de bug à partir d'une demande de bug, comment la PO la relit, comment elle arrive dans le backlog Plane et comment la vie d'un bug envoyé est relue."
sidebar:
  order: 85
---

Un retour qui signale un défaut, et non un souhait, devient une **demande de bug**. Une demande de bug reçoit une **fiche de bug**, pas une story : un court texte vérifié sur l'impact, les étapes pour reproduire et les comportements attendu et constaté. René rédige la fiche, la PO la relit, et elle n'est envoyée dans le backlog Plane que sur le clic de la PO. Elle suit le modèle du graphe des stories.

## Le graphe

Le graphe `bug_sheet` est dans `api/app/bugs/graph.py`.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Le graphe bug_sheet
  accDescr: Le graphe charge le bug, rédige une fiche avec un seul appel au modèle, puis s'arrête à review, où seule la PO décide. Approuver mène à send_to_plane. Régénérer revient à draft. Modifier passe par apply_edit et revient à review. Laisser de côté et reprendre reviennent aussi à review. L'envoi vers Plane n'est atteint que depuis approve.
  load[load_bug]
  draft[draft]
  review[review<br/>interrupt]
  apply[apply_edit]
  approve[approve]
  send[send_to_plane]
  plane[Backlog Plane]
  load --> draft --> review
  review -->|approve| approve --> send --> plane
  review -->|regenerate| draft
  review -->|edit| apply --> review
  review -.->|set_aside, take_back| review
  class load,draft,apply,approve,send step
  class review po
  class plane ext
```

<figcaption>La fiche attend à review ; l'envoi n'est atteint que depuis approve : le clic de la PO est le seul chemin vers Plane.</figcaption>
</figure>

- `load_bug` construit l'entrée de la rédaction à partir de la demande de bug et de ses besoins. Une fonctionnalité est refusée, de même qu'un bug sans besoin à montrer.
- `draft` fait un appel structuré au modèle (`api/app/prompts/draft_bug_sheet.md`). Le code vérifie la réponse et autorise une seule nouvelle tentative : la citation de chaque étape doit être un passage continu des mots du client dans le besoin cité, le module doit être un de ceux du canon, aucun nom de client ne doit apparaître et aucun chiffre ne doit être inventé. Le chemin cloud masque les noms. Le modèle est le choix « stories » de la console.
- `review` est un `interrupt()` et rien d'autre.
- `apply_edit` enregistre les mots de la PO pendant que la fiche attend ou est laissée de côté ; chaque citation reste celle du client, et les faits restent ceux du code.
- `approve` puis `send_to_plane` construit la charge utile par le code et crée le work item. Un envoi qui échoue enregistre une erreur et laisse le fil en attente à ce nœud, pour être rejoué.
- `set_aside` garde la fiche, modifiable ; `take_back` la remet en brouillon.

C'est le code, pas le modèle, qui écrit la **gravité**, les **comptes** et les **preuves** (`api/app/bugs/facts.py`).

## Le stockage

Une fiche de bug est une ligne de la table `story` de genre `bug`, avec les mêmes statuts (brouillon, approuvée, envoyée, laissée de côté) et la même suppression douce qu'une story. Il y a une seule fiche active par bug.

## Routes

| Route | Rôle |
|---|---|
| `POST /bugs/sheets` | Lance le graphe pour une demande de bug |
| `GET /bugs/sheets?request_id=` | Les fiches d'une demande de bug |
| `GET /bugs/sheets/{id}` | Une fiche |
| `POST /bugs/sheets/{id}/resume` | La décision de la PO : `approve`, `set_aside`, `take_back`, `regenerate` ou `edit` |
| `POST /bugs/sheets/{id}/send` | Rejoue un envoi qui a échoué |
| `DELETE /bugs/sheets/{id}` | Suppression douce |
| `POST /bugs/sheets/{id}/restore` | Restaure une fiche supprimée |

## Ce qui arrive dans Plane

La charge utile est un work item dans le backlog (`create_work_item`), jamais dans l'intake, où arrivent les retours clients. Il n'a pas d'état, porte les étiquettes « Bug », `rené` et le module, et une priorité tirée de la gravité qui compte au moment du clic : S1 urgente, S2 haute, S3 moyenne. La gravité fixée par la PO, quand elle en a mis une, l'emporte sur celle du code. La référence est la `external_source` de René et `external_id = bug-<id>` : l'envoi est idempotent. Aucune citation de client ne quitte René : les citations restent sur la fiche de la PO, et le work item porte des clés de retours.

## La vie d'un bug envoyé

Une fois envoyé, un bug a une vie, déduite à chaque lecture du miroir du backlog (voir [Connecteurs](/fr/core/connectors/)) et jamais stockée (`api/app/bugs/life.py`) : `sent` tant que son work item est ouvert ; `fixed` quand l'item est dans le groupe « terminé » de Plane ; `reopened` quand un signalement compté arrive après la correction. Un bug corrigé quitte la réserve de bugs du plan ; un bug rouvert y revient. Plane n'est lu que si une fiche a été envoyée, et quand Plane est injoignable rien ne quitte la réserve : un bug n'est jamais écarté sur une supposition.

Les opérations de la PO sur un bug (`bug_status`, `bug_severity`, `reclassify`) sont des opérations de changement : voir [Modifications et annulation](/fr/core/changes/).

## L'alarme S1

Quand une analyse rend S1 un bug qui ne l'était pas (une nouvelle demande de bug compte), René le dit dans le chat de la personne qui l'a lancée, en nommant le signalement qui a fait basculer (`api/app/bugs/alarm.py`). Le code compare les gravités ; une gravité fixée par la PO ne déclenche rien.

## Activité

Une fiche de bug écrit les mêmes évènements `story.*` qu'une story, avec `data.kind = bug`. Le graphe est silencieux : il n'écrit pas d'évènements de run.

## Voir aussi

- [Le graphe des stories](/fr/core/stories/) : le modèle qu'il suit.
- [Priorisation](/fr/core/prioritization/) : la réserve de bugs et le tri par gravité.
- [Connecteurs](/fr/core/connectors/) : le client Plane et le miroir du backlog.
- [Fiches de bug](/fr/app/bugs/) : la vue de la PO.
