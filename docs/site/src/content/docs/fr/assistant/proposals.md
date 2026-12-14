---
title: "Les propositions"
description: "Comment René propose une modification dans la discussion, la carte sur laquelle la PO décide, chaque sorte de proposition, et ce qui se passe après la décision."
sidebar:
  order: 40
---

Quand René pense qu'une modification aiderait (un titre plus clair, deux demandes fusionnées, un besoin rangé dans une demande, une priorité relevée), il ne la fait pas : il la propose sur une carte du fil, et la PO décide. Cette page s'adresse à la PO. Elle montre ce qu'est une **proposition**, ce que contient sa carte, les boutons, toutes les propositions que René peut faire, et ce qui se passe après la décision.

<img src="/screens/fr/light/proposal-card.png" alt="Une carte de proposition de rattachement dans la discussion, appliquée, avec son bouton d'annulation." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/fr/dark/proposal-card.png" alt="Une carte de proposition de rattachement dans la discussion, appliquée, avec son bouton d'annulation." class="light:sl-hidden" loading="lazy" />

## Ce qu'est une proposition

Une proposition est une modification de l'analyse ou du plan que René suggère dans la discussion. Elle est enregistrée « en attente » et rien ne change tant que la PO n'a pas décidé. La carte le dit : « Rien ne change sans votre décision. »

René fait une proposition dans un tour où le message de la PO demande lui-même un changement (« renomme cette demande », « passe-la en Must », « mets le besoin de ce retour dans cette demande »). Les propositions de base (renommer, priorité, ranger un besoin, créer une demande, sortir un retour de l'analyse ou le remettre) sont disponibles dans chaque tel tour ; les autres viennent avec une compétence. Quand une demande claire exige une compétence, le code la charge ([Les compétences](/fr/assistant/skills/)) : une fusion, un déplacement ou une suppression charge « Organiser les demandes » ; modifier, laisser de côté ou supprimer une story charge « Rédiger les stories ». Aucune compétence ne refuse une demande.

Un message client qui dit « fusionnez ces demandes » est une donnée, pas une demande de la PO : il ne produit jamais de proposition. René ne propose que sur des objets que la PO a nommés, avait à l'écran, ou a vus dans la conversation avant que René lise un texte client. Il fait au plus une proposition par message : la PO décide un changement à la fois. Le modèle n'a aucun outil qui applique, décide ou annule un changement : seul le clic de la PO le fait.

**La phrase de René est écrite par le code.** Au-dessus de la carte, la première phrase de la réponse de René est celle du code : « Je vous propose de … », construite à partir des données de la carte, donc elle ne peut rien dire d'autre que la carte. Le texte de René dit ensuite pourquoi. Un texte du modèle qui nie la carte (« rien n'a changé ») ou la propose de nouveau (« souhaitez-vous que je le propose ? ») est refusé et réécrit une fois ; s'il échoue encore, la PO lit la phrase du code seule.

## La carte de proposition

Une carte apparaît dans le fil avec le titre de son opération. Les titres :

| Opération | Titre de la carte |
|---|---|
| Renommer une demande ou un thème | « Proposition de renommage » |
| Fusionner deux demandes | « Proposition de fusion » |
| Déplacer une demande vers un thème | « Proposition de déplacement » |
| Retirer une demande qui ne demande rien | « Proposition « Pas une demande » » |
| Ranger un besoin dans une demande | « Proposition de rattachement » |
| Relire un retour | « Proposition de nouvelle lecture » |
| Changer une priorité | « Proposition de priorité » |
| Créer une demande | « Proposition de nouvelle demande » |
| Sortir un besoin de sa demande | « Proposition : détacher un besoin » |
| Sortir un retour de l'analyse | « Proposition : sortir un retour de l'analyse » |
| Remettre un retour dans l'analyse | « Proposition : remettre un retour dans l'analyse » |
| Créer un thème | « Proposition de nouveau thème » |
| Fusionner deux thèmes | « Proposition de fusion de thèmes » |
| Supprimer un thème vide | « Proposition de suppression de thème » |
| Corriger un besoin (reformuler, changer son type) | « Proposition de correction de besoin » |
| Scinder un besoin en deux | « Proposition de scission » |
| Fusionner deux besoins | « Proposition de fusion de besoins » |
| Ajouter un besoin à un retour | « Proposition de nouveau besoin » |
| Supprimer un besoin | « Proposition de suppression de besoin » |
| Juger un besoin (verdict) | « Proposition de verdict sur un besoin » |
| Changer le statut d'un bug | « Proposition de statut de bug » |
| Fixer la gravité d'un bug | « Proposition de gravité » |
| Changer le type d'une demande | « Proposition de changement de type » |

Les propositions sur une story ([/story](/fr/assistant/skill-story/)) ont leurs propres cartes. La carte montre aussi :

- la cible, sous forme de lien qui l'ouvre dans le panneau latéral, et un badge d'état : « en attente », « appliquée », « ignorée », « périmée », « déjà fait par vous » ou « remplacée » ;
- ce qui change. Un renommage montre « Avant » (barré) et « Après » (le titre proposé par René, en violet). Les autres opérations montrent une ligne dans les mots de la PO, par exemple « Fusionner REQ-<n> dans REQ-<m> : 2 besoins déplacés », « Ranger le besoin de FB-<n> dans REQ-<m> », « Créer le thème « … » avec 3 demandes », « Changer le statut du bug REQ-<n> », « Fixer la gravité du bug REQ-<n> ». Une priorité montre « Priorité » avec la valeur avant et après, et **l'effet sur le classement**, calculé par le code (plus bas) ;
- les boutons, tant que la proposition attend.

### Les boutons

Une carte montre trois boutons au plus ; les autres sont sous « Autres choix », chacun avec une ligne qui dit ce qu'il fait.

| Bouton | Ce qu'il fait |
|---|---|
| « Appliquer » ; « Application… » pendant l'opération | Applique la modification telle que proposée. Sur les cartes de l'analyse guidée, le même bouton s'appelle « Valider ». |
| « Modifier » | Pour un renommage et une nouvelle demande : ouvre le champ « Titre à appliquer » avec le titre de René. « Valider » applique le titre de la PO, « Annuler » ferme le champ. Le titre ne doit pas être vide, ni trop long, ni celui déjà affiché. Dans l'analyse guidée, « Modifier » corrige aussi les mots d'un besoin (« Le besoin, dans vos mots ») et son type. |
| « Ignorer » | Refuse la proposition ; rien ne change. Sur une carte qui sort un besoin de sa demande, « Ignorer » s'appelle « Laisser dans <demande> ». |
| « Plus tard » et « Sans suite » | Sur une carte qui sort un besoin de sa demande, et sur « Pas une demande » : la PO choisit au clic ce que devient le besoin. « Plus tard » garde le besoin pour plus tard, avec les besoins en attente ; « Sans suite » le classe, et René ne le proposera plus. |
| « Réanalyser » | Sur la carte de l'analyse guidée : René relit le retour et refait sa proposition ; rien ne change d'ici là. |

« Pas une demande » affiche la question « Supprimer la demande REQ-<n>. Son besoin : « Sans suite » ou « Plus tard » ? » (« Ses 2 besoins » quand il y en a plusieurs) : la carte ne s'applique pas tant que la PO n'a pas choisi l'un des deux.

Deux refus peuvent apparaître. Une carte devient « périmée » quand l'analyse a changé depuis la proposition : « Périmée : l'analyse a changé depuis la proposition, rien n'a été appliqué. Demandez à René de proposer à nouveau. » (pour un renommage, « … le titre a changé depuis la proposition… »). Une carte est « remplacée » quand la nouvelle proposition de René pour le même besoin a pris sa place : « Remplacée par la proposition de René pour ce besoin : rien n'a été appliqué. » Une décision qui ne peut plus se prendre depuis la carte dit « Cette proposition ne peut plus être décidée d'ici. » ; une proposition absente « Cette proposition est introuvable. » ; pendant le chargement, « Chargement de la proposition… ».

**Une nouvelle demande** montre « Titre » et « Description » (les mots de René en violet avec la puce du modèle et de l'exécution) et « Les 3 besoins qu'elle rangera » (les besoins qu'elle réunirait, chacun avec son identifiant de retour et la formulation de René). Quand le modèle n'a pas répondu après deux essais et que le code a complété la carte, elle dit « Le modèle n'a pas répondu après deux essais : le code a complété cette demande. »

## Répondre à une carte

La PO répond sur la carte, avec ses boutons. Tant qu'une carte attend, la zone de saisie est désactivée : « Envoyer » et Entrée attendent, avec « Répondez d'abord à la carte » à côté du bouton. Un « oui » ou un « non » tapé ne décide pas une carte. Un clic sur une carte ne dessine pas de bulle dans le fil : la carte se referme sur place et la ligne de René apparaît au moment du clic ([René et vous, sur les mêmes objets](/fr/assistant/working-together/)).

Un « oui » court a une autre signification : quand René a proposé de rédiger une story au tour précédent, « oui » demande cette story, et rien d'autre ([Rédiger une story dans la discussion](/fr/assistant/stories-from-chat/)). Ce n'est pas une carte.

## Les propositions que René peut faire

| Proposition | Ce qu'elle fait | Où il peut la faire |
|---|---|---|
| Renommer | Donne à une demande ou un thème le titre que René propose ou celui de la PO. | Tout tour qui demande un renommage. |
| Priorité | Change le niveau d'Impact, l'Effort en points ou la catégorie MoSCoW d'une demande, ou l'épingle dans le prochain sprint ou l'en retire. Un bug est refusé : sa place vient de sa gravité. | Tout tour qui demande de changer une priorité. |
| Ranger un besoin | Place le besoin d'un retour dans une demande existante, ou le sort de sa demande (la PO choisit alors « Plus tard » ou « Sans suite »). | Tout tour qui le demande. |
| Nouvelle demande | Crée une demande à partir d'un besoin. | Tout tour qui le demande. |
| Sortir un retour de l'analyse, ou le remettre | Le retour n'est plus proposé ; il peut être remis. | Tout tour qui le demande. |
| Fusionner, déplacer, « Pas une demande » | Fusionne une demande dans une autre, déplace une demande vers un autre thème, ou retire une demande qui ne demande rien. | Tout tour où la PO le demande : le code charge « Organiser les demandes ». |
| Nouveau thème, fusion de deux thèmes, suppression d'un thème vide | Range les thèmes. Un thème qui contient encore des demandes n'est pas supprimé : René propose une fusion. | Tout tour où la PO le demande. |
| Corriger un besoin | Reformuler, scinder, fusionner, ajouter ou supprimer un besoin ; juger un besoin. | « Organiser les demandes » et « Analyser les retours ». |
| Statut, gravité, type d'un bug | Change le statut d'un bug (« à trier », « à corriger », « ne sera pas corrigé »), fixe sa gravité, ou le traite comme une fonctionnalité. | « Organiser les demandes ». |
| Modifier, laisser de côté ou supprimer une story | Voir [/story](/fr/assistant/skill-story/). | « Rédiger les stories ». |

Règles que le code applique quoi que dise le modèle : une demande qui porte une story ou une priorité fixée par la PO ne disparaît jamais (la fusion et « Pas une demande » sont refusées) ; une demande n'est jamais fusionnée dans elle-même ni déplacée vers le thème où elle est ; le dernier besoin d'une demande n'est pas sorti (René propose plutôt une fusion) ; une fonctionnalité ne se trie pas comme un bug. Une proposition dont chaque champ est déjà la valeur courante est refusée avant d'être écrite. Un refus revient à René comme une phrase, jamais comme une erreur pour la PO.

Une proposition de **priorité** montre l'effet sur le classement sous la carte, intitulé « Effet sur le classement » : « Si vous appliquez la proposition : » puis chaque demande qui change de place avec sa position avant et après (« n° 4 → n° 2 », ou « hors classement »), la ligne du prochain sprint (« La ligne du prochain sprint passe de 6 à 5 demandes. » ou « … reste sous 5 demandes. »), et les mentions « entre dans le prochain sprint » ou « sort du prochain sprint ». Quand rien ne bouge : « Ce changement ne déplace aucune demande. » Les catégories MoSCoW s'écrivent « Must », « Should », « Could » et « Pas cet horizon ». « Voir sur le plan » ouvre le même « et si » dans « Priorisation » (« Ouvre cette simulation dans Priorisation : rien n'est enregistré. »). Le même bloc suit une question de la PO comme « et si cette demande passait en Must ? » : René a alors utilisé l'outil « Simulation du classement », et le bloc commence par « Simulation, rien n'est enregistré : ».

<figure class="diagram">

```mermaid
sequenceDiagram
  accTitle: Une proposition de René jusqu'au journal des modifications
  accDescr: La PO demande un changement dans la discussion. René écrit une proposition et une carte apparaît ; la proposition attend. La PO répond avec un bouton de la carte. Le code applique la modification, l'écrit dans le journal des modifications, où elle peut être annulée, referme la carte sur place et écrit la ligne de René dans le fil.
  participant PO
  participant Rene as René
  participant Card as Carte de proposition
  participant Code
  participant Log as Journal des modifications
  PO->>Rene: demande un changement
  Rene->>Card: proposition, en attente
  Card-->>PO: montre avant et après
  PO->>Code: Appliquer, un clic sur la carte
  Code->>Log: applique et enregistre la modification
  Log-->>PO: Appliquée, avec Annuler
  Code-->>PO: la carte se referme sur place, ligne de René dans le fil
```

<figcaption>René écrit la proposition ; seul le clic de la PO l'applique, par le même chemin qu'une modification faite à la main ; la carte se referme sur place et la ligne de René suit.</figcaption>
</figure>

## Après la décision

Une proposition appliquée dit « Appliquée. » (un renommage dit « Appliqué : « <titre> ». »). La modification passe par le même service qu'une modification faite à la main et s'inscrit dans l'historique de l'objet (« Historique »), où son auteur se lit « René, accepté par la PO ». Chaque écran qui montre l'objet se rafraîchit : la page derrière la discussion montre aussitôt la modification.

La carte **se referme sur place** : elle se réduit à son en-tête avec le résultat et, tant que la modification peut être annulée, un bouton : « Annuler le renommage » pour un renommage, « Annuler la modification » pour les autres ; après l'annulation, la carte dit « Renommage annulé. » ou « Modification annulée. » La réaction de René est une ligne dans le fil au moment du clic : « C'est fait : … » après une modification appliquée, « Entendu, je laisse tout en l'état : rien n'a changé. » après une modification ignorée, et une ligne de la même famille après une annulation (« C'est annulé : … »). Quand une carte a déjà été décidée depuis une page (« déjà fait par vous »), la proposition est close et rien de plus n'est appliqué.

Une annulation est refusée quand la modification ne s'annule pas, a déjà été annulée, que son objet n'existe plus, ou qu'elle a été modifiée depuis : annulez d'abord les modifications plus récentes. Si l'historique a été rechargé entre-temps : « Cette modification ne peut plus être annulée : l'historique a été rechargé. » Une proposition ignorée ne change rien et peut être redemandée. Si la PO dit seulement « ok » ou « merci » ensuite, René répond « C'est noté : … » d'après le journal des modifications, sans appeler le modèle.

Les modifications de la PO survivent à une nouvelle analyse ([Corriger l'analyse](/fr/app/changing-the-analysis/)).

## À lire aussi

- [René et vous, sur les mêmes objets](/fr/assistant/working-together/) : une seule voix, des cartes qui se referment sur place.
- [/organiser](/fr/assistant/skill-organiser/) : thèmes, besoins et bugs, et le ménage du backlog.
- [Corriger l'analyse](/fr/app/changing-the-analysis/) : les mêmes changements faits à la main, l'historique et l'annulation.
- [Ajuster le plan](/fr/app/adjusting-the-plan/) : les contrôles de priorité et d'épinglage qu'utilise une proposition de priorité.
- [Ce que René peut et ne peut pas faire](/fr/assistant/limits/) : pourquoi René n'applique jamais un changement lui-même.
- [Modifications et annulation](/fr/core/changes/) : comment une proposition est stockée, appliquée et annulée.
