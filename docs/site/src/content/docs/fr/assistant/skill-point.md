---
title: "/point : faire le point"
description: "Comment la compétence /point résume en trois paragraphes ce qui s'est passé depuis votre dernière visite."
sidebar:
  order: 90
---

La compétence `/point` (« Point du jour ») donne à la Product Owner (la PO) un résumé d'une minute : ce qui s'est passé depuis la dernière visite et ce qui a besoin d'une décision. Cette page dit ce que contiennent les trois paragraphes et d'où vient chaque fait.

## Ce que fait /point

Taper `/point` démarre la compétence. René ne fait que lire et résumer. Il ne propose un changement que si la PO le demande, et ne rédige aucune story de lui-même. Chaque chiffre du résumé vient d'un résultat d'outil de ce même message ; René ne compte, ne trie et ne calcule rien lui-même.

Quand rien n'est nouveau depuis la dernière visite, René le dit en une phrase, puis passe à ce qui attend la PO.

## Les trois paragraphes

Le résumé compte exactement trois paragraphes courts, dans cet ordre, sans longue liste à puces.

| Paragraphe | Ce qu'il contient |
|---|---|
| « Depuis votre dernière visite » | Ce qui a changé : les retours arrivés, les analyses et priorisations terminées, les changements appliqués. |
| « Ce qui vous attend » | D'abord les bugs S1 (les plus graves), chacun par sa clé ; aucun : rien n'en est dit. Puis le nombre de stories en brouillon qui attendent la validation de la PO, tel que l'outil le donne, puis chaque brouillon comme une référence cliquable, à la suite sur une ligne ; puis le haut du plan : les demandes qui sont au-dessus de la ligne du prochain sprint. |
| « À surveiller » | Une seule chose, la plus utile : un thème qui monte, un bug S2 qui touche beaucoup de comptes, une demande juste sous la ligne du prochain sprint. |

Les bugs S1 passent avant tout le reste : un bug bloquant attend la PO plus qu'une story, et sa gravité est celle que donne l'outil, jamais déduite des retours. Tous les brouillons en attente sont listés, car les valider est la décision qui attend la PO. Si l'outil en montre moins que le total (il en montre dix au plus), René dit combien il en reste. Les objets sont cités par leurs références, qui s'ouvrent dans le panneau latéral.

Exemple inventé de la forme : « Depuis votre dernière visite, une analyse s'est terminée et a ajouté des retours sur l'export du planning. Ce qui vous attend : trois stories en brouillon à valider, … ; en tête du plan, deux demandes tiennent dans le prochain sprint. À surveiller : la demande juste sous la ligne de coupe, qui gagnerait sa place avec un effort plus petit. »

## D'où viennent les faits

Les faits viennent du fil d'activité, la liste de ce qui s'est passé dans René, écrite par le code et sans texte de client. René le lit avec l'outil `get_activity`, en demandant la période depuis la dernière visite. La dernière visite se compte depuis la conversation précédente de la PO avec René : depuis qu'elle a bougé pour la dernière fois. S'il n'y en a pas, la période est celle des 7 derniers jours, la même fenêtre que le tableau de bord.

René lit ensuite, avec des outils :

- les bugs, les plus graves en tête (la liste des demandes filtrée sur les bugs et triée par gravité, cinq au plus) ;
- les stories en brouillon qui attendent la validation (la liste des stories au statut brouillon, dix au plus) ;
- les trois premières demandes du plan, dans l'ordre du classement ;
- si cela sert, un chiffre de plus, comme le nombre de retours reçus ces 7 derniers jours.

Tous les décomptes, les rangs et la ligne du prochain sprint sont calculés par le code. René n'écrit que les phrases autour.

## À lire aussi

- [Tableau de bord](/fr/app/dashboard/) : la même fenêtre depuis la dernière visite, sous forme de blocs.
- [Les compétences](/fr/assistant/skills/) : démarrer et quitter une compétence.
- [Stories](/fr/app/stories/) : où les brouillons en attente sont relus et validés.
- [Le plan](/fr/method/plan/) : l'horizon et la ligne du prochain sprint.
