---
title: Le tri des bugs
description: Comment le code donne à une demande bug une gravité de S1 à S3, comment la PO la remplace et fixe un statut, comment une fiche de bug arrive dans Plane, et ce que signifie S1.
sidebar:
  order: 60
---

Un bug est quelque chose de déjà vendu qui ne marche pas. René ne le classe pas par RICE, qui pèse la valeur de quelque chose de nouveau. Le code donne plutôt une gravité à chaque demande bug. Cette page s'adresse aux PO et à René.

## Comment un bug est trié

Le code lit les signalements de bug d'une demande et pose deux questions, chacune comptée en comptes, jamais en messages (un compte bruyant reste un compte) :

- Bloquant : au moins 2 comptes ont envoyé un signalement d'urgence 3, le haut de l'échelle d'urgence de l'extraction (quelque chose est cassé ou quelqu'un l'attend).
- Large : au moins 5 comptes le signalent, ou l'un d'eux est un compte enterprise.

| Gravité | Règle | Libellé affiché |
|---|---|---|
| S1 | Bloquant et large | Bloquant et large |
| S2 | Bloquant ou large | Bloquant ou large |
| S3 | Ni l'un ni l'autre | Ni bloquant ni large |

Les seuils (2 et 5) sont la politique de la PO dans la stratégie. Aucun modèle n'intervient. Un signalement marqué comme consigne adressée à une IA est écarté et listé ; un auteur sans compte est un signalement, pas un compte. L'ancienneté (premier et dernier signalement, tendance) s'affiche à côté de la gravité et ne la change jamais. La gravité est calculée à la lecture, jamais enregistrée.

## La gravité et le statut de la PO

La PO peut fixer sa propre gravité. Elle est enregistrée et affichée à côté de celle du code, jamais à sa place : un badge indique « Gravité du code : S2 · La vôtre : S1 », avec la marque de la PO. La gravité qui compte est celle de la PO quand elle en a fixé une, sinon celle du code. « Celle du calcul (Sx) » retire la gravité de la PO. L'alerte S1 (plus bas) suit la gravité qui compte : un bug que la PO fixe en S2 n'en déclenche aucune.

La PO décide aussi d'un statut :

| Statut | Sens |
|---|---|
| « à trier » | Par défaut : aucune décision |
| « à corriger » | Le bug prend sa place dans la réserve de bugs du sprint |
| « ne sera pas corrigé » | Une raison est obligatoire ; le bug quitte la liste des bugs, et la raison reste dans l'historique |

« Changer le type » transforme un bug en fonctionnalité. Il est alors classé par RICE comme toute fonctionnalité, puisqu'un bug n'entre jamais dans RICE mais qu'une fonctionnalité y entre toujours. Dans les écrans, la gravité et le statut se modifient dans la fiche de bug (voir [Bugs et fiches de bug](/fr/app/bugs/)) ; René peut aussi les proposer dans la discussion, et la PO applique ou refuse la proposition.

## La réserve

Les bugs ont leur propre liste dans le plan, avec une réserve de 20 % de l'horizon : 24 points sur 120. La liste est rangée par la gravité qui compte (celle de la PO si elle en a fixé une ; S1, puis S2, puis S3), puis par le plus grand nombre de comptes, puis par la demande la plus ancienne. Un bug corrigé dans Plane, ou « ne sera pas corrigé », quitte la liste. La réserve dimensionne la capacité des fonctionnalités ; elle ne raccourcit pas la liste des bugs. Voir [Le plan](/fr/method/plan/).

Un thème peut produire deux demandes, une fonctionnalité et un bug. Ses signalements de bug forment une demande bug à part dès qu'ils viennent d'au moins 2 comptes distincts. Un seul compte peut tenir à son environnement ; deux comptes font un défaut du produit. Une demande n'est jamais dans les deux listes.

## S1 veut dire maintenant

Un bug S1 est « à traiter maintenant », hors de tout budget, quelle que soit la réserve. Le tableau de bord compte les bugs S1 sous « Bugs à traiter ». Après une analyse, quand un bug passe en S1, René lance une alerte dans la discussion : « Attention : FB-<n> signale un bug bloquant ; REQ-<m> passe en S1. » Le point du moment (`/point`) cite d'abord les bugs S1.

## Du bug à la fiche dans Plane

Un bug n'est pas rédigé en user story mais en fiche de bug. René rédige les mots (titre, impact, étapes pour reproduire, attendu, constaté, module) ; le code écrit ce qui est un fait : la gravité, les comptes qui l'ont signalé et les preuves. Les mots des clients restent tels quels. La PO relit la fiche, la modifie si besoin et la valide avec « Valider et envoyer dans Plane ». Rien n'est écrit dans Plane avant ce clic.

Dans Plane, la fiche devient un élément du backlog, jamais de l'Intake. Elle porte les étiquettes « Bug », `rené` et le module, et aucune citation de client. Sa priorité vient de la gravité qui compte au moment du clic : S1 est urgente, S2 haute, S3 moyenne ; la gravité de la PO l'emporte sur celle du code.

Le bug vit ensuite dans Plane. Le code le relit : quand l'élément est terminé, le bug est corrigé et quitte la liste des bugs, et les comptes qui l'avaient signalé sont listés pour que la PO les prévienne. Si un nouveau signalement de client arrive après la correction, le bug est rouvert et revient dans la liste.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: D'un bug à Plane et retour
  accDescr: Le code calcule la gravité et la PO peut la remplacer. René rédige la fiche de bug, la PO la valide, et elle devient un élément dans Plane. Le code relit Plane : les bugs corrigés quittent la liste, un nouveau signalement rouvre le bug.
  sev[Gravité par le code<br/>la PO peut la remplacer]
  draft[René rédige la fiche<br/>le code écrit les faits]
  approve[La PO valide]
  item[Élément dans Plane]
  life[Corrigé ou rouvert<br/>relu depuis Plane]
  sev --> draft --> approve --> item --> life
  class sev,draft,life step
  class approve po
  class item ext
```

<figcaption>La fiche n'arrive dans Plane que sur le clic de la PO ; Plane est ensuite relu pour suivre le bug.</figcaption>
</figure>

## Un exemple chiffré

Dans les données de démo, la demande bug « Rétablir la fiabilité des réponses de l'assistant Spart AI » est signalée par 18 comptes. Elle est bloquante et large, donc S1, et se place en tête de la liste des bugs. Une demande signalée par un seul compte en urgence 1 est S3.

## Voir aussi

- [Le plan : horizon, MoSCoW, réserve](/fr/method/plan/)
- [Le score RICE](/fr/method/rice/) : pourquoi un bug n'y entre jamais.
- [Bugs et fiches de bug](/fr/app/bugs/) : les utiliser à l'écran.

## Sous le capot

Le code du tri est décrit dans [Le graphe de priorisation et le plan](/fr/core/prioritization/), et le graphe des fiches de bug dans [Les bugs](/fr/core/bugs/).
