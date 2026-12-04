---
title: Formaliser les stories
description: "Bloc 3 : rédaction, critique INVEST et révision, estimation relative, validation du PO, envoi dans Plane."
---

:::note[Construit, écran encore simple]
Le **brouillon**, la **critique INVEST** et ses révisions, l'**estimation relative**, la **validation par le PO**
et l'**envoi dans Plane** sont construits et vérifiés sur la pile : une story rédigée, critiquée et estimée en 58 à
74 s sur le modèle local, validée, un seul work item créé dans Plane avec son estimation. L'écran « User stories »
les montre tous avant que le PO décide.
:::

## Le brouillon (construit)

À partir d'un besoin et des retours qui le justifient, le modèle rédige **une** user story au format du backlog
de Cadenza : titre, « En tant que… je veux… afin que… », 2 à 6 critères d'acceptation Gherkin (Étant donné /
Quand / Alors), hors périmètre, dépendances, questions ouvertes.

- **Ce que le modèle lit** : le besoin et au plus 8 de ses retours, les plus représentatifs, avec leur canal et le
  segment du client. Jamais le nom de l'auteur, jamais un retour signalé comme instruction adressée à une IA.
- **Ce que le code lui fournit** : les modules du produit, les six personas et une story déjà livrée comme exemple
  de format, tirés du canon de Cadenza.
- **Ce que le code vérifie** : le persona est l'un des six, chaque retour cité a bien été montré, deux critères ne
  disent pas la même chose. Une réponse refusée est renvoyée une fois au modèle avec la raison.
- **Ce que le code fixe** : le persona et la liste des retours qui fondent la story (les preuves), à partir des
  numéros que le modèle a cités. Le modèle ne compte rien : les chiffres s'affichent à côté de la story.

**Mesure** (modèle local, une story par thème, en attendant les demandes de fonctionnalité) : 11 stories valides
du premier coup sur 11, de 8 à 11 s chacune ; le persona choisi est celui attendu par le jeu de données pour les 11
thèmes. À noter : pour la résidence des données, les clients demandent un engagement contractuel, et la story le
reprend fidèlement. En faire une story, une tâche juridique ou une option d'hébergement reste une décision du PO.

## La critique INVEST et les révisions (construit)

Un second appel note le brouillon selon INVEST (Indépendante, Négociable, Valuable, Estimable, Small, Testable).

- **Ce que le modèle lit** : la story, délimitée comme une donnée (un modèle l'a écrite à partir de mots de
  clients), une grille avec un repère pour chaque niveau, et les modules de Cadenza, pour juger « indépendante » et
  « valuable » par rapport à ce que le produit fait déjà.
- **Ce qu'il rend** : pour chacune des six lettres, un niveau (`ok`, `fragile` ou `ko`), une raison et, sauf `ok`,
  une correction concrète. Six champs fixes : une lettre ne peut être ni oubliée ni citée deux fois.
- **Ce que le code décide** : la story **passe** quand aucune lettre n'est `ko`. Une story qui ne passe pas est
  réécrite selon les corrections du critique, mêmes preuves, mêmes contrôles, puis critiquée à nouveau : **deux
  révisions au plus**, après quoi elle continue avec son dernier verdict, montré au PO. Une lettre `fragile` est
  montrée avec sa correction mais jamais révisée par l'agent : une révision coûte deux appels et peut abîmer le
  texte, on la réserve à ce qui bloquerait un sprint.
- **Le coût est borné** : 3 appels au modèle par story quand la première critique passe, 7 au pire.

**Mesure** (modèle local, 11 cas : les 5 stories de référence livrées par l'équipe, et 6 copies cassées à la main
sur une lettre chacune) : les 6 lettres cassées sont toutes lues `ko` ; un faux `ko` parmi les 5 bonnes stories
(l'import Trello à 13 points, jugé pas « small »). Sur la pile, le critique a dit à raison `estimable: ko` sur la
story d'hébergement en UE : un engagement contractuel, pas un logiciel à dimensionner.

## L'estimation relative (construit)

Des points de story n'ont de sens que par rapport à un travail que l'équipe a déjà dimensionné. L'agent n'estime donc
jamais en jours : il compare la story aux **cinq stories de référence** de l'équipe, livrées et estimées, à 2, 3, 5,
8 et 13 points (un export CSV, l'export PNG du Gantt, les mentions avec notification, une vue calendrier, l'import
Trello).

- **Ce que le modèle lit** : la story et **toutes** les références avec leurs points, rangées par le code de la plus
  proche à la plus lointaine (similarité calculée sur notre machine). Les montrer toutes, et pas seulement les plus
  proches, permet aux comparaisons d'encadrer les points par en dessous et par au-dessus.
- **Ce qu'il rend** : pour chaque référence, une raison, puis « la story est plus petite », « comparable » ou « la
  story est plus grosse » ; ensuite les points sur l'échelle de Fibonacci, une courte justification et ce qui fait
  le coût (interface, serveur, données, intégration, inconnues). La raison vient avant la relation, et la relation
  nomme la story comme sujet.
- **Ce que le code vérifie**, avec un seul nouvel essai où la raison est renvoyée : chaque référence comparée une
  fois et une seule, aucune autre ; aucun chiffre que le modèle n'a pas lu ; et **chaque relation cohérente avec les
  points**.
- **La règle d'arrondi.** « Plus grosse » qu'une référence demande **au moins** ses points, « plus petite » **au
  plus**, « comparable » le même cran de Fibonacci ou le cran voisin. Une story un peu plus grosse que la 8 et loin
  de la 13 vaut 8.
- **Au-delà de 13 points**, le code demande au modèle 2 ou 3 sous-stories livrables seules ; le PO les voit comme
  un découpage suggéré.
- **Une étape en échec arrive quand même au PO.** Une critique, une révision ou une estimation qui échoue après le
  nouvel essai (réponse invalide, modèle perdu) enregistre pourquoi, et la story continue vers le PO sans cette
  aide. Le brouillon était déjà enregistré : rien n'est perdu.

**Pourquoi cette règle.** Lors de la première porte, le modèle a écrit « plus petite » que la référence à 2 points
tout en donnant 3 points : il décrivait la référence, pas la story. Le code l'a refusé deux fois, et la story est
arrivée au PO sans points, comme prévu. Nommer le sujet a réglé ce point, mais a révélé un trou dans notre propre
contrôle : avec un ordre strict, une story entre deux références voisines (8 et 13) n'avait plus de valeur
possible, et un brouillon réel a été refusé deux fois. Une règle dans le prompt pour ce cas (version 4) a rendu le
modèle moins bon (6 refus sur 15) ; elle a été abandonnée au profit de la règle d'arrondi, vérifiée par le code. Les
chiffres par version du prompt sont sur [Évaluations](/fr/foundations/evaluations/#stories--la-critique-et-lestimation).

## La validation et l'envoi dans Plane (construit)

<figure class="diagram">

```mermaid
flowchart TD
  accTitle: D'une demande à Plane, en passant par le PO
  accDescr: Une demande devient un brouillon. Une critique INVEST le relit ; une révision revient à la critique, 2 au plus. La story est ensuite estimée et le graphe se met en pause pour le PO. Le PO la valide, modifiée ou non, et elle devient un work item dans Plane, puis un export Markdown ; ou la rejette, et rien ne sort de René ; ou la régénère, ce qui donne un nouveau brouillon et une nouvelle pause.
  request[Demande]
  draft[Brouillon]
  critique[Critique INVEST]
  revise[Révision<br/>2 au plus]
  estimate[Estimation]
  review[Le PO relit<br/>le graphe en pause]
  plane[Work item dans Plane]
  export[Export .md]
  rejected[Rien ne sort de René]
  request --> draft --> critique
  critique --> revise --> critique
  critique --> estimate --> review
  review -- valide, modifiée ou non --> plane --> export
  review -- rejette --> rejected
  review -- régénère :<br/>un nouveau brouillon, nouvelle pause --> draft
  class request,export,rejected src
  class draft,critique,revise,estimate step
  class review po
  class plane ext
```

<figcaption>Rien n'est écrit dans Plane tant que le PO n'a pas repris le graphe en pause.</figcaption>
</figure>

- **Pas de story pour un bug** : une demande faite surtout de bugs est refusée avant tout appel au modèle ; un bug
  part au tri par gravité ([tri des bugs](/fr/product/understand/#le-tri-des-bugs-construit)).
- **Pause pour le PO** : le graphe s'arrête (`interrupt()` de LangGraph) et son état est enregistré dans Postgres.
  La pause survit à un redémarrage de l'API. Aucune écriture dans Plane sans la décision du PO.
- **Le PO modifie les mots, pas les preuves** : il peut réécrire le titre, la phrase, les critères ; la liste des
  retours qui fondent la story reste celle fixée par le code. Un persona hors des six est refusé, et la story
  attend toujours.
- **L'estimation suit la story.** La description du work item Plane porte une ligne écrite par le code, par
  exemple « Estimation : 8 points, relative aux stories de référence (plus grosse que BL-01, BL-02, BL-03, BL-04 ;
  plus petite que BL-05) ». Si le PO a modifié le texte, le verdict et l'estimation sont marqués comme décrivant le
  texte rédigé.
- **Les points validés deviennent l'Effort.** Une fois la story validée, ses points remplacent la taille T-shirt
  dans RICE ([prioriser](/fr/product/prioritize/#le-principe--le-modèle-lit-le-code-calcule)). Sur la pile : la
  demande sur les tâches récurrentes est passée d'une taille M à 8 points, et du 3e au 4e rang.
- **Une story, un work item** : le work item porte un identifiant externe (`po-copilot`, `story-<id>`). L'agent le
  cherche avant de créer, et Plane refuse un second work item avec le même identifiant : une reprise après une
  panne ne crée jamais de doublon. Une story ne se décide qu'une fois.
- **Export** : la story en Markdown, avec ses preuves et sa référence Plane (`CAD-…`), est copiée dans le stockage
  (`exports/stories/`).
- **Traçabilité** : chaque passage (le brouillon, chaque décision) est un run de la console développeur, avec ses
  étapes et ses appels au modèle.

L'API : `POST /stories/draft` (rédige et s'arrête), `GET /stories/{id}`, `POST /stories/{id}/resume` avec
`approve`, `reject` ou `regenerate`.

## L'écran de relecture

« User stories » liste les stories par onglet (« En attente », « Envoyées », « Rejetées », « Toutes ») avec leurs points
et leur badge INVEST, et ouvre la plus récente en attente. À côté des mots modifiables, une colonne « Contrôles » montre
chaque lettre INVEST avec son niveau et sa raison, l'estimation avec sa justification et sa comparaison à chaque story
de référence, les facteurs de complexité, le découpage suggéré au-delà de 13 points, et les preuves, chacune ouvrant le
retour dans le panneau latéral. Dès que le PO modifie un mot, les contrôles indiquent qu'ils décrivent le texte rédigé.
La rédaction montre ce qui tourne et un chronomètre : environ une minute sur le modèle local. Puis « Valider et envoyer
dans Plane », « Régénérer » ou « Rejeter ».

## Encore prévu

- **Un lien vers le work item dans Plane** depuis une story envoyée : l'écran montre sa référence (CAD-xx) ; l'URL de
  navigation attend que son format soit vérifié sur l'instance (un seul endroit pour les URL Plane, règle 8).
