---
title: "Les stories : INVEST, estimation, approbation"
description: Comment René rédige une user story, la vérifie sur les six critères INVEST, l'estime en points et attend l'approbation de la PO avant d'écrire quoi que ce soit dans Plane.
sidebar:
  order: 70
---

Une story est une user story rédigée à partir d'une demande. Cette page explique comment elle est vérifiée, estimée et approuvée, et ce que reçoit Plane. Elle s'adresse aux PO et aux relecteurs.

## Les contrôles INVEST

Une fois la story rédigée par René, le modèle la critique sur les six critères INVEST. Pour chacun, il donne un niveau (ok, fragile ou ko), une raison et, si besoin, une correction concrète. Le code décide : la story passe quand aucun critère n'est ko. Un critère fragile est montré à la PO avec sa correction, sans révision.

| Lettre | Critère | Il échoue quand |
|---|---|---|
| I | Indépendante | La story ne peut pas être livrée sans une autre |
| N | Négociable | Elle impose une solution au lieu d'un besoin |
| V | Utile | Le bénéfice pour l'utilisateur n'est pas clair |
| E | Estimable | L'équipe ne peut pas la chiffrer |
| S | Petite | Elle ne tient pas dans un sprint |
| T | Testable | Personne ne peut dire quand elle est terminée |

## Réviser

Une story qui ne passe pas est révisée puis critiquée de nouveau, jusqu'à 2 révisions. Après la deuxième, la story est estimée telle quelle, avec le verdict « ne passe pas » conservé. La PO voit le verdict sur la story : « INVEST validée » (aucun critère n'est bloquant) ou « INVEST à revoir » (au moins un l'est).

## Modifier, laisser de côté, supprimer

La PO peut changer une story avant de l'approuver. Chaque partie de la story (titre, phrase, critères, éléments de liste, points) a un crayon, et le champ prend la place du texte ; les mots de la PO se posent sur sa couleur dans le texte de René (voir [Vos modifications et celles de René](/fr/app/your-edits/)), et la critique reste indiquée « Critiquée avant vos modifications », puisque son verdict porte sur le texte rédigé par l'agent. La persona et les preuves ne se modifient pas. La PO peut aussi fixer ses propres points pour la story (« Vos points pour cette story »). « Régénérer » demande à René un nouveau brouillon. « Laisser de côté » met la story à l'écart, et « Reprendre » la ramène. « Supprimer » la supprime, et « Annuler » défait la suppression ; une story déjà validée ou envoyée dans Plane ne se supprime pas (« Une story validée ou envoyée dans Plane ne se supprime pas. »). Une demande peut porter plusieurs stories.

Dans la discussion, René peut aussi proposer ces modifications, une mise de côté ou une suppression sur une carte, et rédige des fiches de bug. Une proposition ne change rien tant que la PO ne l'applique pas.

## Estimer

Une story est estimée par comparaison avec les stories de référence de l'équipe, jamais en jours, sur l'échelle de Fibonacci : 1, 2, 3, 5, 8, 13, 21 points. Le modèle dit pour chaque référence si la story est plus petite, comparable ou plus grosse. Le code vérifie que ces comparaisons tiennent avec les points (plus grosse : au moins les points de la référence ; plus petite : au plus ; comparable : le même pas de l'échelle ou un pas d'écart) et refuse l'estimation sinon, avec une nouvelle tentative. Au-dessus de 13 points, une story est trop grosse pour un sprint et le code demande au modèle de la découper. Les points d'une story approuvée alimentent l'Effort de la demande dans [le score RICE](/fr/method/rice/#effort) ; les points propres de la PO, quand elle en a fixé, sont les points de la story.

## Approuver avant Plane

Rien n'est écrit dans Plane sans l'approbation de la PO. Le graphe des stories rédige, critique et estime, puis s'arrête sur l'écran de relecture. La PO approuve, modifie, laisse la story de côté ou la supprime. Seule l'approbation, « Valider et envoyer dans Plane », reprend le graphe et crée l'élément. Dans la discussion, René ne fait que rédiger un brouillon, et seulement quand le message de la PO le demande ; aucun outil de René n'écrit dans Plane.

## Ce que reçoit Plane

La PO voit la charge exacte avant d'approuver. Elle contient :

| Champ | Valeur |
|---|---|
| Titre | Le titre de la story |
| Description | La story, avec une section « Pourquoi » : le problème, les énoncés des besoins et des liens vers les retours. Aucune citation de client |
| Étiquettes | `rené` et le module de la story |
| Priorité | Selon la catégorie MoSCoW de la demande : Must est haute, Should moyenne, Could basse |
| Parent | L'élément du backlog rapproché, quand la demande en a un |
| Points | Quand la PO a choisi d'autres points que l'estimation de René, une ligne de la description : « Points : 8, choisis par la PO. » |
| Id externe | `story-<id>`, pour qu'une story reste un seul élément même si une nouvelle tentative passe deux fois |

Si l'envoi échoue, l'erreur est enregistrée et une nouvelle tentative réussit sans créer de doublon.

## Voir aussi

- [Le tri des bugs](/fr/method/bug-triage/) : un bug reçoit une fiche de bug plutôt qu'une story.
- [Les stories dans l'application](/fr/app/stories/)
- [Le plan : horizon, MoSCoW, réserve](/fr/method/plan/) : d'où vient la priorité.

## Sous le capot

Le graphe des stories et la charge Plane sont décrits dans [Le graphe des stories](/fr/core/stories/).
