---
title: "Ingestion"
description: "Comment les retours venus des e-mails, de Plane et de l'application deviennent des retours normalisés et stockés."
sidebar:
  order: 50
---

Cette page décrit le graphe `ingest` : comment un message de l'un des quatre canaux devient une ligne de la table `feedback`. Elle s'adresse aux développeurs. Le graphe n'utilise aucun modèle : il récupère, normalise, déduplique et stocke, si bien qu'un passage prend quelques secondes et donne le même résultat sur la même entrée. C'est l'entrée fixe de tout le reste ; le reste du pipeline en dérive et peut être reconstruit.

Un **retour** est un message d'un client : un e-mail, un ticket Intake de Plane, un commentaire sous un work item Plane, ou un message in-app.

## Sources

| Canal | Source | Ce qui est lu |
|---|---|---|
| `email` | Mailpit, la boîte du support | Les messages envoyés à l'adresse du support, sans les mails de notification propres à Plane (ils portent un tag que la requête exclut) |
| `intake` | Intake de Plane | Les tickets de la file Intake du projet |
| `comment` | Commentaires Plane | Les commentaires sous les work items du projet |
| `inapp` | Stockage objet | Un fichier JSON par message sous `drops/inapp/`, tel que le widget in-app l'écrit |

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Le graphe ingest
  accDescr: Quatre étapes de récupération s'exécutent en parallèle, une par canal. La normalisation des messages attend les quatre, puis les doublons sont écartés, les retours sont enregistrés, les messages de l'équipe relayés sont rattachés au compte qu'ils nomment, et les charges brutes des nouvelles lignes sont archivées. Aucun modèle n'est appelé.
  fetch[Récupérer les quatre canaux<br/>en parallèle]
  normalize[Normaliser les messages]
  dedupe[Écarter les doublons]
  save[Enregistrer les retours]
  attribute[Rattacher les relayés]
  archive[Archiver les charges brutes]
  fetch --> normalize --> dedupe --> save --> attribute --> archive
  class fetch,normalize,dedupe,save,attribute,archive step
```

<figcaption>Les quatre récupérations sont `fetch_mailpit`, `fetch_plane_intake`, `fetch_plane_comments` et `fetch_storage_drops` ; aucune étape n'appelle un modèle.</figcaption>
</figure>

Une source qui échoue (Plane arrêté, stockage injoignable) enregistre une `error` dans les comptes de son canal et ne renvoie rien. Les autres canaux sont quand même ingérés, et le passage suivant reprend les éléments manquants. Un élément illisible compte comme `failed` et le reste de son canal continue. Pour chaque canal, `fetched = new + skipped + failed`.

## Normalisation

`api/app/ingest/normalize.py` contient des fonctions pures, une règle par champ quel que soit le canal :

- `source_ref` est l'id stable propre au canal : le Message-ID de l'e-mail, l'id d'intake ou de commentaire de Plane, l'`id` du dépôt. Avec le canal, c'est la clé naturelle de la ligne.
- `received_at` est le moment où le client a écrit le message : l'en-tête `Date` de l'e-mail, la date de la ligne de relais pour les éléments Plane, le `submitted_at` du dépôt.
- `raw_text` est le texte du client, après l'objet ou le titre du ticket quand il y en a un.
- `account_id` vient du domaine de l'e-mail de l'expéditeur : chaque compte client possède un domaine, donc un nouveau collègue qui écrit au support reste ce client.
- `content_hash` identifie le même auteur disant les mêmes mots (à la casse et aux espaces près), d'un canal à l'autre.

Plane ne peut porter ni l'expéditeur ni une date passée ; le texte relayé dans Plane commence donc par un paragraphe fixe qui contient l'expéditeur et la date, comme le fait un transfert de helpdesk, et l'ingestion le relit. Un commentaire Plane sans cette ligne a été tapé par l'équipe Cadenza et n'est pas un retour client : il est ignoré. Il en va de même de chaque commentaire sous un work item propre à René, une story ou une fiche de bug qu'il a envoyée (reconnue à sa `external_source`) : ce qui s'y dit est le travail de l'équipe sur son item, jamais un nouveau retour client. Un ticket Intake sans cette ligne est conservé, avec un expéditeur inconnu.

## Stockage

`save_feedback` insère les nouvelles lignes dans une courte transaction. `attribute_relayed` traite ensuite les messages écrits par l'équipe de Cadenza elle-même (le domaine de la boîte du support, qui n'appartient à aucun compte) : chacun est marqué comme auteur interne et rattaché au seul compte que son texte nomme par son nom complet, repéré en mots entiers dans une liste fermée de comptes. Un message d'équipe qui ne nomme aucun compte, ou plusieurs, reste sans rattachement et n'est jamais retenté ; il est tout de même listé pour la PO. L'étape lit toutes les lignes stockées encore sans compte, donc les lignes des passages précédents sont traitées aussi.

`archive_payloads` s'exécute en dernier et seulement pour les lignes qui viennent d'être insérées : il copie chaque charge brute sous le préfixe `raw/` du bucket, une seule fois, comme preuve. L'archivage est au mieux : une panne du stockage ne fait donc jamais perdre une ligne.

`save_feedback` informe aussi le journal de travail du run, une entrée par retour amené : `new` quand ce run l'a enregistré, sinon l'id du retour qui le contenait déjà (les mêmes mots venus d'un autre canal). Il n'enregistre que des canaux et des codes ([René en direct](/fr/core/live/)).

Un passage est enveloppé dans une ligne `run`, avec les comptes par canal dans ses statistiques, et sa trace se termine par le même rapport. `make ingest` et `POST /ingest/run` appellent le même code. Une seule ingestion à la fois (409 sinon), et aucune pendant que la console charge le jeu de données.

## Retour de test depuis Flux

Le « Recevoir un retour client » de Flux livre un retour fictif pour tester, écrit par le générateur ou par la personne qui teste. Une fois relu par la PO, l'API le livre dans son canal, puis lance l'ingestion, qui le lit comme n'importe quel autre message. Les administrateurs et les relecteurs peuvent tous deux l'utiliser (`POST /flux/sample/send` ; voir [API](/fr/core/api/)). Il est refusé tant qu'une ingestion, une analyse ou un chargement tourne, et l'élément est daté du moment réel où il a été écrit. La personne laisse ensuite le retour non lu ou lance l'analyse.

## Idempotence

Lancer l'ingestion deux fois donne la même table :

- La base impose l'unicité sur `(channel, source_ref)`, et l'insertion ignore les conflits : deux passages simultanés stockent donc chaque message une seule fois.
- Les e-mails déjà stockés ne sont pas téléchargés de nouveau : leur Message-ID est dans la liste.
- `drop_duplicates` écarte toute autre clé connue, ainsi qu'un message dont le `content_hash` est déjà stocké : les mêmes mots du même auteur ne sont donc gardés qu'une fois.
- L'archivage ne touche que les nouvelles lignes.

## À lire aussi

- [Connecteurs](/fr/core/connectors/) : les clients qui récupèrent chaque canal.
- [Le graphe d'analyse](/fr/core/analysis/) : ce qui lit ensuite les retours stockés.
- [Données](/fr/core/data/) : la table `feedback` et les préfixes de stockage.
