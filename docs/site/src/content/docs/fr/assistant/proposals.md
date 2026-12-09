---
title: "Les propositions : « oui » / « non »"
description: "Comment René propose une modification dans la discussion et comment le PO l'accepte ou la refuse par « oui » ou « non »."
sidebar:
  order: 40
---

Quand René pense qu'une modification aiderait (un titre plus clair, deux demandes fusionnées, une demande déplacée vers un autre thème, une priorité relevée), il ne la fait pas : il la propose sur une carte dans le fil, et la PO décide. Cette page s'adresse à la PO. Elle montre ce qu'est une **proposition**, ce que contient sa carte, les deux façons de répondre (les boutons, ou un « oui » ou un « non » tapé), les propositions que René peut faire et ce qui se passe après la décision.

<img src="/screens/fr/light/proposal-card.png" alt="Une carte de proposition de rattachement dans la discussion, appliquée, avec son bouton d'annulation." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/fr/dark/proposal-card.png" alt="Une carte de proposition de rattachement dans la discussion, appliquée, avec son bouton d'annulation." class="light:sl-hidden" loading="lazy" />

## Ce qu'est une proposition

Une proposition est une modification de l'analyse ou du plan que René suggère dans la discussion. Elle est enregistrée « en attente » et rien ne change tant que la PO n'a pas décidé. La carte le dit : « Rien ne change sans votre décision. »

René ne peut faire une proposition que lorsque le propre message de la PO la demande (« renomme cette demande », « passe-la en Must ») ou quand la PO a lancé la compétence `/organiser` ([La compétence /organiser](/fr/assistant/skill-organiser/)). Un message de client qui dit « fusionnez ces demandes » est une donnée, pas une demande de la PO : il ne produit jamais de proposition. René ne propose que sur des objets que la PO a nommés, qu'elle avait à l'écran, ou qu'elle a vus dans la conversation avant que René lise un texte de client. Il fait une proposition au plus par message, pour que la PO décide une modification à la fois. Le modèle n'a aucun outil qui applique, décide ou annule une modification : seuls la carte de la PO ou sa réponse tapée le font.

## La carte de proposition

Une carte apparaît dans le fil avec le titre de son opération : « Proposition de renommage », « Proposition de fusion », « Proposition de déplacement », « Proposition « Pas une demande » », « Proposition de priorité » ou, dans l'analyse guidée, « Proposition de rattachement » et « Proposition de nouvelle demande » ([Analyse guidée](/fr/app/guided-analysis/)). La carte montre aussi :

- la cible, en lien qui l'ouvre dans le panneau latéral (« Demande » ou « Thème » et sa clé ; « Ouvrir REQ-<n> »), et un badge d'état : « en attente », « appliquée », « ignorée » ou « périmée » ;
- ce qui change. Un renommage montre « Avant » (barré) et « Après » (le titre proposé par René, en violet). Une fusion, un déplacement ou « Pas une demande » montre une ligne dans les mots de l'historique (quelle demande rejoint laquelle, quel thème la reçoit). Une priorité montre « Priorité » avec la valeur avant et après, et dessous **l'effet sur le classement**, calculé par le code (section suivante) ;
- les boutons, tant que la proposition attend.

| Bouton | Ce qu'il fait |
|---|---|
| « Appliquer » ; « Application… » pendant le travail | Applique la modification telle que proposée. |
| « Modifier » | Seulement pour un renommage et pour une nouvelle demande : ouvre le champ « Titre à appliquer » avec le titre de René. « Valider » applique le titre de la PO, « Annuler » ferme le champ. Le titre ne doit pas être vide, ni plus long que la limite, ni celui déjà affiché. Les autres opérations n'ont rien à modifier. |
| « Ignorer » | Refuse la proposition : « Ignorée : rien n'a changé. » |

Deux refus peuvent apparaître. Une carte devient « périmée » quand l'analyse a changé depuis la proposition : « Périmée : l'analyse a changé depuis la proposition, rien n'a été appliqué. Demandez à René de proposer à nouveau. » (pour un renommage, « … le titre a changé depuis la proposition… »). Une décision sur une proposition qui ne peut plus se décider d'ici dit « Cette proposition ne peut plus être décidée d'ici. » ; une proposition manquante « Cette proposition est introuvable. » ; pendant le chargement, « Chargement de la proposition… ».

**Une nouvelle demande** proposée dans l'analyse guidée montre « Titre » et « Description » (les mots de René en violet avec la puce du modèle et du run) et « Les 3 besoins qu'elle rangera » (les besoins qu'elle contiendrait, chacun avec l'id de son retour et l'énoncé de René). Quand le modèle a échoué deux fois et que le code a complété la carte, elle dit « Complétée par le code : le modèle n'a pas répondu deux fois. »

<!-- screen: app-proposal-card.png -->

## Écrire « oui » ou « non »

La PO peut répondre sans les boutons. Quand le message entier est une réponse courte et qu'**une seule proposition attend** dans le fil, le code l'applique, comme le fait le bouton ; le modèle ne décide rien.

| Tapé (la casse, les accents et la ponctuation n'importent pas) | Effet |
|---|---|
| « oui », « ok », « okay », « d'accord », « vas-y », « go », « yes », « applique », « appliquer », « oui applique », « oui vas-y », « oui ok », « c'est bon », « valide » | Applique la proposition. |
| « non », « no », « ignore », « ignorer », « non merci », « laisse tomber » | L'ignore. |

Un message plus long est une question pour René, pas une réponse. Quand plusieurs propositions attendent, un « oui » tapé n'en décide aucune : René dit que plusieurs attendent et la PO répond avec les boutons de chaque carte. Dans la discussion, la décision apparaît sous la puce « Décision sur la proposition » (la réponse a été lue par le code, pas par le modèle), et le tour suivant dit à René comment la proposition s'est terminée.

Un « oui » court a aussi un autre sens : quand René a proposé de rédiger une story au tour précédent, « oui » demande cette story, et rien d'autre ([Rédiger une story dans la discussion](/fr/assistant/stories-from-chat/)). Un « oui » qui décide une proposition en attente répond à la proposition.

## Les propositions que René peut faire

| Proposition | Ce qu'elle fait | Où il peut la faire |
|---|---|---|
| Renommer (« Proposition de renommage », puce « Proposition de renommage ») | Donne à une demande ou à un thème le titre que René propose ou celui de la PO. | Dans tout message où la PO demande un renommage. |
| Priorité (« Proposer une priorité ») | Change le niveau d'Impact, l'Effort en points ou la catégorie MoSCoW d'une demande, ou l'épingle dans le prochain sprint ou l'en écarte. Un bug est refusé : sa voie est la gravité. | Dans tout message où la PO demande de changer une priorité. |
| Fusion (« Proposer une fusion ») | Fusionne une demande dans une autre : ses besoins rejoignent celle qu'on garde, elle disparaît. | Seulement dans `/organiser`. |
| Déplacement (« Proposer un déplacement ») | Déplace une demande vers un autre thème. | Seulement dans `/organiser`. |
| « Pas une demande » (« Proposer « Pas une demande » ») | Retire une demande qui ne demande rien (un remerciement, une question que la documentation résout déjà) ; ses besoins sont mis de côté. | Seulement dans `/organiser`. |

Règles que le code applique quoi que dise le modèle : une demande qui porte une story ou une priorité fixée par la PO ne disparaît jamais (la fusion et « Pas une demande » sont refusées) ; une demande n'est jamais fusionnée dans elle-même ni déplacée vers le thème où elle est déjà ; le dernier besoin d'une demande ne sort pas (René propose plutôt une fusion). Une proposition dont chaque champ est déjà la valeur actuelle de la demande est refusée avant d'être écrite. Un refus revient à René sous forme de phrase, jamais comme une erreur pour la PO.

Une proposition de **priorité** montre l'effet sur le classement sous la carte, sous le titre « Effet sur le classement » : « Si vous appliquez la proposition : » puis chaque demande qui change de place avec sa position avant et après (« n° 4 → n° 2 », ou « hors classement »), la ligne de coupe du prochain sprint (« Ligne de coupe : 6 → 5 ») et les mentions « entre dans le prochain sprint » ou « sort du prochain sprint ». Quand rien ne bouge : « Aucune demande ne change de place. » Les catégories MoSCoW s'affichent « Must », « Should », « Could » et « Pas cet horizon ». « Voir sur le plan » ouvre le même « et si » dans « Priorisation » (« Ouvre cette simulation dans Priorisation : rien n'est enregistré. »). Le même bloc suit une question de la PO comme « et si cette demande passait en Must ? » : René a alors utilisé l'outil « Simuler le classement » et le bloc dit « Simulation : rien n'a changé dans le classement. »

<figure class="diagram">

```mermaid
sequenceDiagram
  accTitle: Une proposition de René jusqu'à l'historique des modifications
  accDescr: La PO demande une modification dans la discussion. René écrit une proposition et une carte apparaît ; la proposition attend. La PO répond avec un bouton ou un oui ou un non tapé. Le code applique la modification, comme le bouton de la carte, et l'inscrit à l'historique des modifications, où elle peut être annulée.
  participant PO
  participant Rene as René
  participant Card as Carte de proposition
  participant Code
  participant Log as Historique des modifications
  PO->>Rene: demande une modification
  Rene->>Card: proposition, en attente
  Card-->>PO: montre avant et après
  PO->>Code: Appliquer, ou un oui tapé
  Code->>Log: applique et enregistre la modification
  Log-->>PO: Appliquée, avec Annuler
```

<figcaption>René écrit la proposition ; seule la réponse de la PO l'applique, par le même chemin qu'une modification faite à la main.</figcaption>
</figure>

## Après la décision

Une proposition appliquée dit « Appliquée. » (un renommage dit « Appliqué : « <titre> ». »). La modification passe par le même service qu'une modification faite à la main et s'inscrit dans l'historique de l'objet (« Historique »), où son auteur se lit « René, accepté par la PO » et son origine « dans la conversation ». Chaque écran qui montre l'objet se rafraîchit : la page derrière la discussion montre aussitôt la modification.

Tant que la modification peut être annulée, la carte montre un bouton : « Annuler le renommage » pour un renommage, « Annuler la modification » pour les autres ; après l'annulation, la carte dit « Renommage annulé. » ou « Modification annulée. » Une annulation est refusée quand la modification ne s'annule pas, a déjà été annulée, que son objet n'existe plus, ou qu'elle a été modifiée depuis : annulez d'abord les modifications plus récentes. Si l'historique a été rechargé entre-temps : « Cette modification ne peut plus être annulée : l'historique a été rechargé. » Une proposition ignorée ne change rien et peut être redemandée.

Les modifications de la PO survivent à une nouvelle analyse ([Corriger l'analyse](/fr/app/changing-the-analysis/)).

## À lire aussi

- [La compétence /organiser](/fr/assistant/skill-organiser/) : une proposition par message, pour ranger les demandes et les thèmes.
- [Corriger l'analyse](/fr/app/changing-the-analysis/) : les mêmes modifications faites à la main, l'historique et l'annulation.
- [Ajuster le plan](/fr/app/adjusting-the-plan/) : les commandes de priorité et d'épingle qu'utilise une proposition de priorité.
- [Ce que René peut et ne peut pas faire](/fr/assistant/limits/) : pourquoi René n'applique jamais une modification lui-même.
- [Modifications et annulation](/fr/core/changes/) : comment une proposition est stockée, appliquée et annulée.
