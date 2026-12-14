---
title: "Lire un écran"
description: "Les conventions communes à tous les écrans : le violet pour ce que l'IA écrit, les pastilles de provenance, les nombres neutres, les identifiants de preuve, les badges et les raccourcis clavier."
sidebar:
  order: 20
---

Chaque écran de René App mélange trois auteurs : René (un modèle de langage), le code et la PO. Cette page explique comment les écrans marquent chaque auteur de la même façon partout, pour qu'une PO à qui l'on demande « d'où vient ce nombre ? » puisse répondre à partir de l'écran seul. Elle liste aussi les contrôles que tous les écrans partagent : les espaces à deux volets, les cartes au survol, les états d'erreur et les états vides, et les raccourcis clavier de toute l'application.

## Ce que l'IA écrit est en violet

Tout ce que le modèle a jugé ou écrit est composé dans un seul violet : la lecture d'un retour, le nom et le résumé d'un thème, le titre et la description d'une demande, un niveau d'Impact et sa justification, l'explication d'un rang, le texte d'une story, une réponse dans la conversation. Un long bloc reçoit un fin filet violet à sa gauche ; un texte court en ligne reçoit devant lui la marque de René, une petite marque du produit.

## Deux couleurs, deux auteurs

Les mots de la PO ont leur propre couleur : un jaune-vert pâle, avec une petite marque de personne et la pastille « Vous ». Un titre écrit par René porte la marque de René en violet ; quand la PO renomme un thème ou une demande, le titre prend la couleur et la marque de la PO, et son infobulle dit « Renommé par vous ». Les autres infobulles sont « Modifié par vous » et « Reformulé par vous ».

La marque va à qui a écrit les mots définitifs, et l'historique des modifications tranche : une proposition de René que la PO a appliquée telle quelle reste à René ; un texte que la PO a ensuite reformulé est à la PO. Une nouvelle analyse ne remplace jamais un titre choisi par la PO. À côté d'un niveau d'Impact fixé par la PO, la marque « fixé par la PO » dit la même chose.

Quand la PO modifie un texte écrit par René, ses mots se placent sur sa couleur à l'intérieur du texte de René : on voit quels mots sont à qui. [Vos modifications et celles de René](/fr/app/your-edits/) décrit cette modification marquée et où chaque modification se fait. Pendant que René travaille, les lignes, les cartes et la navigation le montrent en direct : [René au travail](/fr/app/rene-at-work/).

Une story en attente de relecture dit : « Brouillon écrit par le modèle : relisez-le et corrigez-le avant de valider. »

Le texte d'un client n'est jamais violet, même quand René a choisi la phrase à citer. Il s'affiche en texte simple, les mots du client, et n'est jamais traité comme une instruction. [Le panneau latéral](/fr/app/side-panel/) montre comment un retour affiche à la fois ses mots et la lecture de René.

## Les pastilles de provenance

À côté d'un contenu écrit par l'IA, une petite pastille violette nomme son auteur : « René · medium » ou « René · gemma-4 » et, sur les écrans qui montrent l'exécution, « · RUN-&lt;n&gt; ». Le mot après « René » est le nom court de la famille du modèle. Quand l'API ne sait pas quel modèle a écrit un élément, la pastille dit « René » seul et n'invente jamais de modèle.

Un clic sur la pastille ouvre « Écrit par le modèle », une petite carte avec :

| Ligne | Contenu |
|---|---|
| « Fournisseur » | « Serveur auto-hébergé » pour le modèle local, ou « Mistral (cloud) ». Quand le serveur auto-hébergé a un nom d'affichage dans la configuration, la pastille montre ce nom. |
| « Modèle » | L'identifiant complet du modèle. |
| « Prompts » | Les prompts utilisés pour écrire le texte. |
| « Exécution » | L'exécution, sous forme de clé `RUN-<n>`. |
| « Date » | Le moment où le texte a été écrit. |

Quand le modèle est connu mais pas l'exécution, la carte dit « Exécution exacte non identifiable : l'horloge de démo est figée. » Quand le modèle lui-même n'est pas enregistré, elle dit « Le modèle qui l'a écrit n'est pas enregistré pour cet élément. »

Chaque carte se termine par la règle que suit tout le produit : « Le modèle lit et rédige. Les nombres, les rangs, les scores et les dates sont calculés par le code. »

Dans la conversation, une pastille violette semblable nomme le modèle qui répond (« medium · Mistral » ou « gemma-4 · Local »). Son menu est décrit sur [La fenêtre de discussion](/fr/assistant/window/).

## Les nombres calculés par le code sont neutres

Les comptes, les comptes clients, Reach, Confidence, RICE, les rangs, les gravités, les points de capacité et les dates sont composés en encre simple, en chiffres à chasse fixe, jamais en violet. Le code calcule la même entrée de la même façon à chaque fois.

Quand le contraste apprend quelque chose, une petite marque en pointillés « calculé » se place à côté d'une valeur. Elle apparaît par exemple à côté d'un score RICE, dont le facteur Impact est violet parce que le modèle l'a jugé. Son infobulle dit « Calculé par le code à partir des données, sans modèle. »

Quand la PO corrige un jugement (un niveau d'Impact, un Effort, un plafond MoSCoW), la valeur quitte le violet et prend une petite marque « fixé par la PO ». La valeur du modèle n'est jamais perdue : la PO peut y revenir. La gravité d'un bug suit la même règle : le badge garde la gravité calculée par le code et montre celle de la PO à côté, par exemple « Gravité du code : S2 · La vôtre : S1 », avec la marque de personne sur la valeur de la PO ; « Celle du calcul » dans le dialogue de gravité retire la sienne. Voir [Bugs et fiches de bug](/fr/app/bugs/). Voir [Ajuster le plan](/fr/app/adjusting-the-plan/).

## Les ids de preuve

Chaque thème, score et story garde les retours qui le justifient. Chaque retour a un id de la forme `FB-<n>`, affiché comme une petite pastille à chasse fixe ; les demandes, les thèmes et les stories ont les leurs (`REQ-<n>`, `TH-<n>`, `US-<n>`). Les éléments de travail de Plane gardent leur référence Plane. Le préfixe dit ce que l'id nomme ; le numéro seul ne dit rien.

Un clic sur un id, un titre ou une ligne ouvre l'objet dans [le panneau latéral](/fr/app/side-panel/), sans quitter la page. Le panneau ne se ferme que sur un clic de la PO en dehors de lui, sur sa croix ✕ ou sur <kbd>Échap</kbd>. L'id d'un retour nomme un message ; le panneau montre alors les mots du client, la lecture qu'en fait René et où ils ont mené.

## Les badges de statut

La couleur est un signal et vient toujours avec du texte. Le libellé porte le sens ; la couleur ne fait que le répéter.

| Couleur | Sens | Exemples |
|---|---|---|
| Ambre | Attention | « En hausse », « Signalé » / « Retour signalé », une story en attente de relecture |
| Rouge | Bugs | « Bug · S1 » teinté avec une marque pleine, « Bug · S2 » cerné avec une marque creuse, « Bug · S3 » neutre |
| Bleu | Ce que le dernier traitement vient de produire | « Nouveau » sur un bug signalé pour la première fois depuis la dernière visite |
| Vert | Tout va bien ou approuvé | « Opérationnel », « Livré », une story approuvée ou envoyée |
| Neutre | Tout le reste | le type d'une fonctionnalité, un statut simple |

Le badge d'un bug se lit « Bug · S1 », « Bug · S2 » ou « Bug · S3 » ; son infobulle donne le niveau : « Bloquant et large », « Bloquant ou large », « Ni bloquant ni large ». [Le tri des bugs](/fr/method/bug-triage/) explique la règle.

La pastille de modèle de la conversation et le choix du modèle dans « Réglages » utilisent des mots d'état pour les fournisseurs de modèles : les noms « Local » et « Mistral », et les problèmes « injoignable », « mal configuré » et « modèle absent ». [Réglages et état du système](/fr/app/settings/) liste les mots de l'état de santé.

## Les espaces à deux volets

« Flux » montre deux volets côte à côte (le flux et le backlog) autour d'un séparateur.

- **Faites glisser le séparateur** pour régler la largeur des volets ; la disposition est mémorisée par navigateur. « Largeur des colonnes » est son nom pour les lecteurs d'écran, et son infobulle dit « Glisser pour régler la largeur, double-clic pour revenir à la répartition par défaut (flèches au clavier). »
- **Double-cliquez sur le séparateur**, ou appuyez sur <kbd>Entrée</kbd> dessus, pour revenir à la répartition par défaut.
- **Au clavier**, mettez le séparateur au point et utilisez les flèches (<kbd>←</kbd> <kbd>→</kbd> sur un séparateur vertical, <kbd>↑</kbd> <kbd>↓</kbd> sur un séparateur horizontal) ; <kbd>Maj</kbd> agrandit les pas ; <kbd>Début</kbd> et <kbd>Fin</kbd> vont aux limites.
- **La largeur et le repli.** Dans « Flux », la largeur des volets est gardée dans le navigateur d'une visite à l'autre ; un repli ne dure que le temps de la visite.
- **Repliez un volet** avec le bouton de son en-tête : « Replier « Retours » ». Un volet replié devient un rail étroit ; « Déplier « Retours » » le ramène. Un seul volet est replié à la fois. <kbd>[</kbd> replie le premier volet et <kbd>]</kbd> le second, quand la fenêtre fait au moins 1100 px de large et que le focus n'est pas dans un champ de texte.
- **Sous 1100 px**, les deux volets deviennent deux onglets, un seul visible à la fois.

« Stories » est aussi un espace à deux volets : la liste et la lecture de la story ou de la fiche de bug choisie. Sous 1100 px, ses volets deviennent les onglets « Stories » et « Lecture ».

## Les aperçus au survol

Arrêter le pointeur sur la pastille d'un objet (ou la sélectionner au clavier) ouvre, après un court délai, une petite carte avec ce qu'il faut à la PO pour décider de l'ouvrir :

- une demande : son titre complet, son type, sa place dans le backlog, ses preuves ;
- un thème : son nom complet et sa taille ;
- une story : son titre et son statut ;
- un élément de travail : sa référence Plane et son titre ;
- un titre que la PO a changé porte la pastille « Vous » ;
- un retour : son canal, sa date et son compte (une entreprise, jamais une personne), et les premiers mots de son texte. Un retour signalé le dit et n'affiche pas d'extrait.

La clé dans la carte ouvre aussi l'objet dans le panneau latéral. Aucune carte n'apparaît pour l'objet que le panneau montre déjà.

## Erreurs et états vides

Une liste sans rien à montrer dit pourquoi, dans une note calme d'une ligne, jamais une zone vide : par exemple « Aucun retour ne correspond à ces filtres. » ou « Aucune modification pour l'instant. ». La page de chaque écran nomme ses propres états vides.

Quand l'API est injoignable ou refuse une demande, une note rouge donne un message en mots simples, puis le détail technique du serveur, en anglais, après « Détail technique : ». Les messages selon la cause :

| Cause | Message |
|---|---|
| Aucune réponse de l'API | « L'API de René ne répond pas. Vérifiez l'état du système, puis réessayez. » |
| Introuvable (404) | « Élément introuvable. » |
| Conflit (409) | « Action impossible pour l'instant : une autre action est en cours ou déjà faite. » |
| Valeur invalide (422) | « La demande a été refusée : une valeur n'est pas valide. » |
| Le modèle a mal répondu (502, 503) | « Le modèle n'a pas répondu correctement. Réessayez dans un instant, ou changez de modèle dans les réglages. » |
| Tout autre statut | « Erreur inattendue de l'API (HTTP &lt;statut&gt;). » |

Une note ambre (au lieu de rouge) marque un refus attendu, comme un traitement déjà en cours. « Réessayer » apparaît là où recommencer a un sens. Pendant le chargement, des gabarits gris de la taille des vraies lignes tiennent la place, et « Chargement… » est le libellé de chargement.

## Raccourcis clavier

| Touches | Où | Effet |
|---|---|---|
| <kbd>⌘</kbd> <kbd>K</kbd> (<kbd>Ctrl</kbd> <kbd>K</kbd> sous Windows et Linux) | Partout | Ouvre la fenêtre de discussion de René, ou la réduit quand elle est ouverte : « Ouvrir ou réduire » |
| <kbd>Entrée</kbd> | Zone de message de la conversation | Envoie le message |
| <kbd>Maj</kbd> <kbd>Entrée</kbd> | Zone de message de la conversation | Nouvelle ligne |
| <kbd>Échap</kbd> | Panneau latéral | Ferme le panneau et rend le focus à ce qui l'a ouvert |
| <kbd>Échap</kbd> | « Flux » | Ferme d'abord le panneau ; puis efface les lignes cochées, puis le retour choisi, puis le filtre du backlog |
| <kbd>Échap</kbd> | Un champ en cours de modification dans le panneau | Quitte le champ ; le panneau reste ouvert |
| <kbd>j</kbd> / <kbd>k</kbd> | « Flux » | Retour suivant / précédent ; avec <kbd>Maj</kbd>, étend la sélection |
| <kbd>o</kbd> ou <kbd>Entrée</kbd> | « Flux » | Ouvre le retour dans le panneau |
| <kbd>u</kbd> / <kbd>U</kbd> | « Flux » | Marque le retour comme lu ou non lu / marque toute la vue comme lue |
| <kbd>x</kbd> | « Flux » | Coche le retour |
| <kbd>a</kbd> | « Flux » | Envoie les retours cochés à l'analyse de René |
| <kbd>/</kbd> | « Flux » et « Stories » | Va au champ de recherche |
| <kbd>?</kbd> | « Flux » | Ouvre la feuille « Raccourcis clavier » |
| <kbd>J</kbd> / <kbd>K</kbd> | « Stories » (disposition en liste) | Story ou fiche de bug suivante / précédente |
| <kbd>Tab</kbd> / <kbd>Maj</kbd> <kbd>Tab</kbd> | Panneau latéral | Boucle à l'intérieur du panneau |
| <kbd>[</kbd> / <kbd>]</kbd> | Espaces à deux volets (1100 px et plus) | Replie ou déplie le premier / le second volet |
| <kbd>←</kbd> <kbd>→</kbd> <kbd>↑</kbd> <kbd>↓</kbd>, <kbd>Maj</kbd>, <kbd>Début</kbd>, <kbd>Fin</kbd>, <kbd>Entrée</kbd> | Séparateur au point | Déplace, déplace plus loin, va à une limite, rétablit la répartition |
| <kbd>↑</kbd> <kbd>↓</kbd>, <kbd>Entrée</kbd> ou <kbd>Tab</kbd>, <kbd>Échap</kbd> | Sélecteur `@` et menu `/` de la conversation | Déplace, choisit, ferme |

Les touches du flux n'agissent jamais pendant une saisie dans un champ, avec un modificateur autre que <kbd>Maj</kbd>, ni sous une boîte de dialogue ou un menu. Les autres touches de la conversation (tailles de la fenêtre, historique, fils) sont sur [La fenêtre de discussion](/fr/assistant/window/).

## À lire aussi

- [Le panneau latéral](/fr/app/side-panel/) : le panneau unique qui ouvre chaque objet de la chaîne.
- [Vos modifications et celles de René](/fr/app/your-edits/) : la couleur de la PO, la modification marquée, l'annulation.
- [René au travail](/fr/app/rene-at-work/) : ce que les écrans montrent pendant que René travaille.
- [La méthode de René](/fr/method/) : qui juge, qui calcule, et pourquoi les couleurs veulent dire ce qu'elles veulent dire.
- [La fenêtre de discussion](/fr/assistant/window/) : les touches et les tailles de la fenêtre de René.
- [Ajuster le plan](/fr/app/adjusting-the-plan/) : comment une valeur de la PO remplace celle du modèle.
