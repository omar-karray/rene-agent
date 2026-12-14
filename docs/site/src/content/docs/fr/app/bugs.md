---
title: "Bugs et fiches de bug"
description: "Où sont les bugs, comment la PO décide de leur gravité et de leur statut, comment René rédige une fiche de bug, ce qui part dans Plane, et comment un bug envoyé est suivi jusqu'à sa correction ou son retour."
sidebar:
  order: 125
---

Un bug est quelque chose de déjà vendu qui ne marche pas. René ne classe pas les bugs avec RICE ; le code donne à chaque bug une gravité ([Tri des bugs](/fr/method/bug-triage/)), la PO décide quoi en faire et, pour un bug qui mérite un suivi, René rédige une **fiche de bug** qui part dans Plane quand la PO l'approuve. Cette page suit un bug de la liste jusqu'à Plane, et retour. Les libellés sont ceux du produit.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Un bug, du tri à Plane et retour
  accDescr: Le code donne au bug une gravité que la PO peut remplacer. La PO demande la fiche, René la rédige, la PO la relit et l'approuve, et un élément de travail est créé dans le backlog Plane. Le bug est ensuite relu depuis Plane comme corrigé ou réouvert.
  triage[Gravité par le code<br/>la PO peut la remplacer]
  ask[Rédiger la fiche]
  draft[René rédige la fiche]
  review[La PO relit<br/>et approuve]
  item[Élément de travail dans Plane]
  life[Relu depuis Plane :<br/>corrigé ou réouvert]
  triage --> ask --> draft --> review --> item --> life
  class triage src
  class ask,draft step
  class review po
  class item,life ext
```

<figcaption>Le code fixe la gravité, René écrit la fiche, seule l'approbation de la PO écrit dans Plane, et l'état dans Plane est relu.</figcaption>
</figure>

## Où sont les bugs

Les bugs sont une vue de « Priorisation ». Choisissez « Bugs » dans « Vue du plan » ([Le plan](/fr/app/prioritization/)). Le tableau liste chaque bug, le plus grave en premier, avec les colonnes « Gravité », la clé, le titre (de René), « Comptes » (les comptes qui le signalent), « Dernier » (la date du dernier signalement), « Statut » (la décision de la PO) et « Fiche » (où en est la fiche). L'indication dit « Triés par gravité, dans la réserve. Un bug n'est jamais classé avec les fonctionnalités. »

Sous le tableau, « Sortis de la voie » est replié : les bugs corrigés dans Plane, ou marqués « ne sera pas corrigé ».

Le plan réserve de la capacité aux bugs : « Réserve bugs · 20 % par sprint » dans la vue en cartes, et « n S1 à traiter maintenant » compte les bugs S1 qui n'attendent aucun budget. Dans « Cartes », les bugs sont des cartes dans les colonnes S1, S2 et S3 ; on ne peut pas les glisser, car la place d'un bug vient de sa gravité ([Tri des bugs](/fr/method/bug-triage/)).

## Ce que décide la PO

**Statut.** Trois valeurs : « à trier » (par défaut : rien n'est décidé), « à corriger » (le bug prend sa place dans la réserve de bugs) et « ne sera pas corrigé » (la PO doit donner une raison, et le bug quitte la voie).

**Gravité.** Le code calcule une gravité, de S1 à S3, à partir des signalements. La PO peut fixer la sienne. Les deux s'affichent : le badge dit « Gravité du code : S2 · La vôtre : S1 » avec la marque de personne, et la gravité de la PO compte. « Celle du calcul (S2) » retire le choix de la PO et revient à celle du code.

**Type.** « Changer le type » transforme un bug en demande de fonctionnalité. Elle est alors classée par RICE avec les fonctionnalités. L'inverse est aussi proposé sur une fonctionnalité qui est en réalité un défaut.

Où le faire : le volet de la fiche de bug dans « Stories » a une section « Triage » avec les faits du code et, à côté de la gravité et du statut de la PO, « Modifier ». Le changement de type est dans le panneau d'une demande ([Le panneau latéral](/fr/app/side-panel/)). René peut aussi proposer une gravité, un statut ou un changement de type dans la conversation, qui s'applique quand la PO accepte ([Travailler avec René](/fr/assistant/working-together/)). Chaque changement est dans l'historique et peut être annulé ([Vos modifications et celles de René](/fr/app/your-edits/)).

## La fiche de bug

Dans le tableau des bugs, survoler une ligne montre « Rédiger la fiche ». Cela écrit « Rédige la fiche du bug REQ-n. » dans la conversation avec René, « Demander à René ». René rédige alors la fiche, qui apparaît dans « Stories » comme une carte à relire ([Stories](/fr/app/stories/)), et dans la conversation comme une carte.

Une fiche a ces champs : « Titre », « Impact », « Étapes pour reproduire » (chaque étape est une action de René posée sur les mots du client, tels quels, et le retour qui les a dits), « Attendu », « Constaté », « Module », « Comptes » (les comptes qui signalent) et « Preuves » (les retours sur lesquels elle repose). René écrit les mots. Le code écrit la gravité, les comptes et les preuves. La fiche dit « Les mots des clients restent tels quels. » : les citations de clients ne se modifient pas.

La décision est celle d'une story : « Valider et envoyer dans Plane » l'approuve et l'envoie ; « Modifier » la modifie (les mots, jamais les citations de clients) ; « Régénérer » fait récrire la fiche par René à partir des mêmes retours ; « ··· » ouvre « Laisser de côté » (gardée dans « De côté » de Stories) et « Supprimer » (annulable avec « Annuler »). Une fiche laissée de côté se reprend avec « Reprendre ». Une fiche déjà validée ou envoyée ne se supprime pas. Une fiche n'arrive dans Plane que sur le clic de la PO sur « Valider et envoyer dans Plane ». Si l'envoi échoue, rien n'est perdu et « Réessayer l'envoi » le relance, sans créer un second élément.

## Ce qui part dans Plane

Une fiche approuvée devient un **élément de travail dans le backlog de Plane**, jamais dans l'intake (où arrivent les retours clients). Elle porte les étiquettes « Bug », celle propre à René et le module de la fiche. Sa priorité vient de la gravité qui compte au moment du clic de la PO : S1 urgente, S2 haute, S3 moyenne, et la gravité de la PO l'emporte sur celle du code. La description contient l'impact, les étapes (chacune avec la clé de son retour), le comportement attendu et constaté, la gravité et les comptes. **Aucune citation de client ne quitte René** : l'équipe suit les clés. La PO voit exactement cet aperçu avant d'approuver.

## Après l'envoi

René relit l'état de l'élément dans Plane. La fiche dit « dans Plane » avec la référence de l'élément, puis :

- **« Corrigé dans Plane »** : l'élément est terminé. Le bug quitte la voie, et René liste les comptes qui l'avaient signalé, pour que la PO puisse les prévenir. René ne rédige aucun message aux clients.
- **« Réouvert »** : un nouveau signalement est arrivé après la correction. Le bug repasse à « à trier » et revient dans la voie, et la fiche dit « semble revenu » avec le nombre de nouveaux signalements.

## L'alarme S1

Quand une analyse, ou une étape de l'analyse guidée, fait passer un bug en S1, René le dit à la fin du traitement : « Attention : FB-<n> signale un bug bloquant ; REQ-<n> passe en S1. » Un bug S1 se traite maintenant, quoi que contienne la réserve. Voir [Tri des bugs](/fr/method/bug-triage/#s1-veut-dire-maintenant).

## À lire aussi

- [Tri des bugs](/fr/method/bug-triage/) : la règle de gravité.
- [Stories](/fr/app/stories/) : le bureau de relecture où attendent les fiches.
- [Corriger l'analyse](/fr/app/changing-the-analysis/) : les autres modifications possibles.

## Sous le capot

Le graphe de la fiche de bug est décrit sur [Bugs](/fr/core/bugs/).
