---
title: "Modifications et annulation"
description: "Comment le graphe des modifications applique, prévisualise et annule les opérations sur l'analyse, et comment elles survivent à une réinitialisation."
sidebar:
  order: 100
---

Cette page décrit comment la PO modifie l'analyse que René a dérivée : les opérations, leur aperçu, la façon dont une modification est appliquée, enregistrée et annulée, et les modifications qui survivent à une réinitialisation de l'analyse. Elle s'adresse aux développeurs. Toute modification passe par un seul service, `api/app/changes/service.py`, avec un seul jeu de règles et un seul registre, que la PO la fasse sur une page, l'accepte sur une carte que René a écrite dans la discussion, ou la décide dans l'analyse guidée. Aucun modèle n'applique une modification.

Une **modification** est une opération appliquée à l'analyse : elle a un acteur (`po`, `rene` ou `pipeline`), une voie d'entrée (`screen`, `chat` ou `run`), les lignes touchées avant et après, et l'inverse qui l'annule. Une **proposition** est une modification que René suggère dans la discussion ; elle attend la PO.

## Opérations

Chaque opération est un module pur sous `api/app/changes/ops/`, qui contient ses contrôles, son diff et son inverse ; `ops/__init__.py` les liste toutes, et en ajouter une revient à ajouter un module et une ligne à cet endroit.

| Opération | Ce qu'elle fait | Refusée quand |
|---|---|---|
| `rename` | Fixe le titre propre à la PO sur une demande, ou le libellé sur un thème, affiché à la place de celui qui a été généré | Le titre est vide, trop long, ou identique à celui affiché |
| `merge` | Déplace les besoins d'une demande absorbée vers la demande conservée et supprime la demande absorbée | Les deux sont la même demande, ou l'absorbée porte une story ou une priorité de la PO |
| `move` | Déplace une demande vers un autre thème | Le thème est celui où se trouve déjà la demande |
| `delete` (« Pas une demande ») | Supprime une demande et met ses besoins de côté, pour que le regroupement ne les relise jamais | La demande porte une story ou une priorité de la PO |
| `place` | Déplace un besoin vers une demande, depuis une autre demande, depuis les besoins ouverts ou depuis ceux mis de côté | Le besoin y est déjà, ou il est le dernier besoin de sa demande |
| `reprioritize` | Remplace le niveau d'Impact, l'Effort, le plafond MoSCoW ou l'épingle du prochain sprint d'une demande, avec une note | La demande est un bug, ou le nouvel état est l'état actuel |
| `create` | Crée, à partir de besoins ouverts, une demande que René a écrite dans l'analyse guidée | Un besoin n'est pas ouvert. Proposée seulement : aucune page ne l'applique directement |

Le texte d'une demande ou d'un thème tient en deux colonnes, celle générée et celle de la PO (`po_title`, `po_label`, nulles tant qu'elle n'en fixe pas). Chaque écran, l'assistant et le brouillon de story affichent le texte de la PO quand il existe, au moyen d'une seule fonction en Python et de son jumeau en SQL. Aucune exécution n'écrit le texte de la PO.

Les cibles sont nommées par une clé typée (`REQ-<n>` pour une demande, `TH-<n>` pour un thème) ; un besoin n'a pas de clé et apparaît sous la forme `need:<n>` dans une entrée du registre.

## Aperçu

`POST /changes/preview` prend les arguments d'une opération et renvoie ce qu'elle ferait maintenant, sous forme de diff, ou la raison pour laquelle elle ne peut pas s'appliquer (`same_request`, `same_theme`, `last_need`, `has_story`, `has_po_priority`). Rien n'est écrit. Les écrans affichent l'aperçu avant que la PO confirme.

## Application

Chaque méthode du service est une transaction. Les lignes qu'une opération lit sont chargées sous verrou de ligne, avec la demande de chaque besoin et le thème de chaque demande, si bien que deux modifications d'une même ligne s'exécutent l'une après l'autre. Les écritures suivent un vocabulaire fermé (fixer le texte de la PO, poser la marque de conservation, le thème, les besoins, supprimer ou insérer une demande, fixer une priorité), puis ce qui est dérivé des besoins suit : les centroïdes et les preuves des demandes, les membres et les centroïdes des thèmes. Le service écrit l'entrée du registre des modifications et un événement d'activité (`change.applied`) dans la même transaction.

Les voies d'entrée, avec les mêmes règles :

- **Sur une page.** `POST /changes` applique aussitôt après la confirmation de la PO (acteur `po`, par `screen`) ; `POST /requests/{id}/rename` et `POST /themes/{id}/rename` sont les raccourcis de renommage.
- **Dans la discussion.** L'outil de René écrit une proposition ; le graphe `changes` (`load_proposal`, `await_decision`, `apply_decision`) se met en pause sur `interrupt()`. `POST /proposals/{id}/decision` avec `apply`, `edit` ou `reject`, ou un « oui » ou un « non » saisi que le code lit, le reprend (acteur `rene`, par `chat`). Une proposition déjà décidée répond de nouveau avec son résultat et n'écrit rien, si bien qu'un double clic n'applique qu'une fois. Une cible qui a changé depuis la proposition la rend `stale`, non appliquée. Un fil par proposition, `proposal-<id>`, avec point de contrôle dans Postgres.
- **Dans l'analyse guidée.** Chaque placement est une proposition décidée dans le panneau Flux (acteur `rene`, par `screen`).

## Annulation

Une annulation applique l'inverse de l'entrée sans appel au modèle, une seule fois, tant que les lignes sont dans l'état où la modification les a laissées. C'est une entrée à part entière (`undoes_id` nomme l'entrée qu'elle inverse), et une annulation ne s'annule pas à son tour.

<figure class="diagram">

```mermaid
sequenceDiagram
  accTitle: Appliquer et annuler une modification
  accDescr: La PO prévisualise une modification et la confirme. Le service verrouille les lignes, vérifie les règles de l'opération, écrit la modification, actualise ce qui est dérivé des besoins et enregistre une entrée avec son inverse, dans une seule transaction. Ensuite, la PO demande l'annulation ; le service vérifie que les lignes contiennent toujours ce que la modification a laissé, applique l'inverse et enregistre une entrée à part.
  participant PO
  participant API as Service des modifications
  participant DB as Postgres
  PO->>API: prévisualise l'opération
  API-->>PO: le diff, ou pourquoi elle ne peut pas s'appliquer
  PO->>API: confirme
  API->>DB: verrouille les lignes, vérifie, écrit, actualise les données dérivées
  API->>DB: enregistre l'entrée avec son inverse
  API-->>PO: l'entrée
  PO->>API: annule l'entrée
  API->>DB: vérifie que les lignes sont comme la modification les a laissées
  API->>DB: applique l'inverse, enregistre une entrée qui l'annule
  API-->>PO: l'entrée d'annulation, ou la raison du refus
```

<figcaption>Une transaction par étape ; l'inverse est stocké avec la modification, donc une annulation n'a pas besoin de modèle.</figcaption>
</figure>

`POST /changes/{id}/undo` répond 409 avec une raison quand l'annulation est impossible : `not_undoable`, `already_undone`, `target_gone` ou `changed_since`. Une dérogation ultérieure sur la même demande, par exemple, rend la précédente `changed_since` : la PO annule d'abord la plus récente. `GET /changes?target=REQ-<n>` liste l'historique d'une cible, la plus récente en premier, chaque entrée indiquant si elle peut être annulée maintenant.

## Sort d'une modification

`GET /changes/fate?target=REQ-<n>` dit ce qu'est devenue une demande disparue, en le lisant dans le registre, puisqu'aucune ligne ne garde de colonne « fusionnée dans » :

| Sort | Sens |
|---|---|
| `merge` | La demande a été fusionnée dans une autre ; la réponse nomme la demande qui détient maintenant ses besoins |
| `delete` | La demande a été mise de côté comme « Pas une demande » |

La réponse dit aussi par quelle modification et si elle peut encore être annulée. Elle est 404 quand la demande existe ou que le registre n'en dit rien. Un lien vers une demande disparue suit celle-ci jusqu'à la demande qui détient ses besoins.

## Survie aux réinitialisations

Les retours clients sont l'entrée fixe ; tout ce qui en est dérivé peut être effacé et reconstruit. Une réinitialisation de l'analyse efface ce que René a regroupé et construit, et conserve ce que la PO a façonné. Les modifications de la PO écrivent quatre faits, avec un horodatage chacun, et rien d'autre ne les écrit (un test y astreint tous les autres modules) :

| Fait | Posé quand |
|---|---|
| `theme.po_kept_at`, `request.po_kept_at` | La PO a renommé la ligne, fusionné dedans, l'a déplacée ou y a placé un besoin, ou a accepté une demande que René a créée |
| `feedback_need.excluded_at` | La PO a mis un besoin de côté avec « Pas une demande » |
| `feedback.reading_frozen_at` | Un besoin du retour est conservé, donc sa lecture est celle de la PO |

Les lignes conservées forment une cascade, dérivée et jamais stockée : un thème conservé garde ses demandes ; une demande conservée garde ses besoins (et un besoin mis de côté reste de côté) ; un besoin conservé fige la lecture de son retour, de sorte qu'une réinitialisation des lectures ne vide jamais une demande conservée. L'étape de lecture ne remplace jamais une lecture figée. Les dérogations de la PO sont conservées avec les demandes qu'elle a priorisées.

La marque est collante : une annulation restaure les lignes, jamais la marque, puisqu'une autre modification de la PO peut s'appuyer dessus. La réinitialisation de la console propose d'oublier les décisions de la PO, ce qui efface d'abord les quatre faits pour que les mêmes instructions effacent tout. Une réinitialisation supprime aussi les work items Plane propres à René (ceux dont `external_source = po-copilot`), jamais le backlog de départ, l'Intake ni les commentaires, et refuse de s'exécuter tant qu'une exécution est vivante.

## À lire aussi

- [Le graphe de l'assistant](/fr/core/assistant/) : comment les propositions sont écrites dans la discussion.
- [Le graphe d'analyse](/fr/core/analysis/) : ce qu'une nouvelle exécution fait des lignes conservées.
- [Le graphe de priorisation et le plan](/fr/core/prioritization/) : dérogations et épingles comme modifications `reprioritize`.
- [Données](/fr/core/data/) : les tables `change_proposal` et `change_log`.
