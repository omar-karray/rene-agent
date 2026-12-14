---
title: "René App"
description: "Les six écrans de René App, l'en-tête et la boucle du Product Owner, de la lecture des retours à l'envoi d'une story."
sidebar:
  order: 10
---

René App est l'application web de la Product Owner (PO) de Cadenza, un SaaS de gestion de projet fictif. René en est le copilote : il lit les retours des clients (e-mails, tickets Intake dans Plane, commentaires sous les éléments du backlog et messages laissés dans l'application), les regroupe en thèmes et en demandes, classe ce qu'il faut construire et rédige des user stories et des fiches de bug. La PO lit, corrige et décide : seule une story ou une fiche de bug approuvée par la PO atteint le backlog Plane. Cette page donne la carte : les six écrans, la boucle que suit la PO, l'en-tête, et ce qui suit le sélecteur de langue. Le produit parle français par défaut ; les noms d'écran sont cités tels qu'ils apparaissent.

## Les six écrans

La navigation de l'en-tête suit la chaîne de la PO, de gauche à droite. Chaque écran répond à une question.

| Écran | Adresse | Ce que l'on y fait | Page |
|---|---|---|---|
| « Tableau de bord » | `/` | Voir ce qui a changé depuis votre dernière visite et ce qui vous attend | [Tableau de bord](/fr/app/dashboard/) |
| « Flux » | `/flux` | Lire les retours à mesure qu'ils arrivent, à côté du backlog Plane | [Flux](/fr/app/flux/) |
| « Analyse » | `/analyse` | Lire les thèmes trouvés par René, les thèmes en hausse et les demandes hors de tout thème | [Analyse : les thèmes](/fr/app/analysis/) |
| « Demandes » | `/demandes` | Parcourir toutes les demandes de fonctionnalités et de bugs, avec leurs preuves | [Demandes](/fr/app/requests/) |
| « Priorisation » | `/priorisation` | Lire le plan, comprendre chaque rang, essayer une lentille ou une épingle | [Priorisation](/fr/app/prioritization/) |
| « Stories » | `/stories` | Rédiger, relire, approuver et envoyer les user stories dans Plane | [Stories](/fr/app/stories/) |

Deux pages de plus se tiennent hors de la chaîne : « Réglages » (`/reglages`), atteinte par l'engrenage, et « État du système », sa dernière section ([Réglages et état du système](/fr/app/settings/)).

Les anciens liens ouvrent toujours le bon écran : un lien vers `/insights` ou `/themes` ouvre « Analyse » ; un lien vers un thème (`/themes/<n>`) ouvre sa page sous « Analyse » ; `/demandes?tab=…` ouvre « Priorisation » ; `/etat` ouvre « Réglages » à sa section d'état du système.

## La boucle du PO

La PO lit les retours, tranche ce que René a compris de chaque message, décide où va chaque besoin, lit le plan, et approuve les stories et les fiches de bug qui partent dans Plane. René propose à chaque étape ; les étapes ambre sont celles de la PO, et seule une approbation écrit dans Plane.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Des retours clients au backlog Plane
  accDescr: Les retours clients arrivent par quatre canaux et René les lit. À l'étape 1, la PO tranche les besoins trouvés par René. À l'étape 2, René propose où va chaque besoin et dit pourquoi ; la PO valide. Les demandes et les thèmes suivent, et le code construit le plan. Pour une fonctionnalité René rédige une story, pour un bug une fiche de bug. La PO approuve l'une ou l'autre, et alors seulement un élément de travail est créé dans Plane.
  feedback[Retours<br/>e-mail, Intake, commentaires, in-app]
  read[René lit chaque message]
  needs[Étape 1 : la PO<br/>tranche les besoins]
  routes[Étape 2 : René propose<br/>où va chaque besoin, et pourquoi]
  validate[La PO valide]
  plan[Demandes, thèmes<br/>et plan, par le code]
  story[René rédige une story]
  sheet[René rédige une fiche de bug]
  approve[La PO approuve]
  plane[Élément de travail dans Plane]
  feedback --> read --> needs --> routes --> validate --> plan
  plan --> story --> approve
  plan --> sheet --> approve
  approve --> plane
  class feedback src
  class read,routes,story,sheet step
  class plan src
  class needs,validate,approve po
  class plane ext
```

<figcaption>La PO tranche les besoins et les routes, puis approuve ce qui part dans Plane ; une fonctionnalité mène à une story, un bug à une fiche de bug.</figcaption>
</figure>

1. **Lire.** « Tableau de bord » dit ce qui a changé ; « Flux » montre les messages et les éléments du backlog où ils mènent. René lit chaque message et en extrait les besoins.
2. **Comprendre.** Dans l'analyse guidée, la PO tranche les besoins de chaque message (étape 1), puis voit où René rangerait chaque besoin et pourquoi, et valide (étape 2) ([Analyse guidée](/fr/app/guided-analysis/)). « Analyse » montre ensuite les thèmes regroupés par René, et « Demandes » liste les demandes. La PO peut renommer, fusionner ou déplacer ce que René a regroupé ([Corriger l'analyse](/fr/app/changing-the-analysis/)).
3. **Décider.** « Priorisation » ordonne les fonctionnalités sur les prochains sprints et garde une réserve pour les bugs. La PO corrige les jugements qui pilotent l'ordre ([Ajuster le plan](/fr/app/adjusting-the-plan/)). Les bugs ont leur propre vue et leur propre chemin ([Bugs et fiches de bug](/fr/app/bugs/)).
4. **Écrire.** « Stories » contient les brouillons que René a rédigés pour les demandes du haut, vérifiés et estimés, et les fiches de bug. La PO corrige les mots.
5. **Pousser.** La PO approuve une story ou une fiche de bug ; alors seulement elle devient un élément de travail dans Plane, dont la description nomme les retours clients qui la soutiennent, sans jamais les citer.

Trois sortes de travail se font sur chaque écran, et les écrans les gardent distinctes pour que la PO sache qui a fait quoi : René lit et écrit (un texte écrit par un modèle de langage, en violet), le code compte et calcule (nombres, rangs, dates, jamais par le modèle), et la PO décide. [Lire un écran](/fr/app/reading-a-screen/) décrit les marques, et [Vos modifications et celles de René](/fr/app/your-edits/) dit comment les mots de la PO se distinguent de ceux de René : la couleur et la marque de la PO, et la pastille « Vous ». Quand René travaille, les écrans le montrent ([René au travail](/fr/app/rene-at-work/)).

## L'en-tête

L'en-tête est le même sur chaque écran, de gauche à droite :

- **Le logotype**, « René » avec la ligne « Le copilote des PO » dessous ; un clic ouvre « Tableau de bord ».
- **La navigation**, une région nommée « Écrans » : les six écrans, l'écran courant en encre pleine avec un filet dessous. Sous 1024 px de large, les six écrans passent dans un bouton de menu nommé « Ouvrir le menu des écrans », avec l'écran courant coché.
- **Le lien vers la documentation**, « Documentation » (« Docs » quand le produit est en anglais) avec une flèche sortante, ouvre cette documentation dans un nouvel onglet : les pages françaises pour le produit en français, les pages anglaises pour le produit en anglais.
- **L'engrenage**, nommé « Réglages », ouvre l'écran des réglages.
- **Le menu de langue**, « Langue », avec « Français » et « English ».
- **Le menu de thème**, « Thème », avec « Clair », « Sombre » et « Système » (suivre l'ordinateur).
- **Le menu du compte**, un avatar tout à droite. Connecté, il affiche les initiales de la personne et se nomme « Ouvrir le menu du compte (&lt;nom&gt;) ». Il ouvre le nom de la personne, son adresse e-mail et son rôle (« Administrateur » ou « Relecteur »), puis « Réglages » et « Se déconnecter ». Sur une machine sans connexion, il affiche une icône de personne et ouvre « Session locale » ; son « Se déconnecter » ouvre un aperçu de la page de connexion de René. Le menu du compte est décrit dans [Réglages et état du système](/fr/app/settings/#les-menus-de-len-tête).

Pendant qu'un traitement travaille sur une page, la marque de René bouge à côté du nom de cette page dans la navigation ([René au travail](/fr/app/rene-at-work/)). Le menu du compte d'un administrateur contient aussi un outil de développeur, « Activity panel » ([Réglages](/fr/app/settings/), [Activité](/fr/console/activity/)). L'en-tête reste en haut pendant le défilement. Chaque écran se termine par une ligne de pied de page qui crédite l'auteur du produit. Les menus sont décrits sur [Réglages et état du système](/fr/app/settings/).

## René est dans chaque écran

La fenêtre de discussion de René s'ouvre depuis une pastille en bas à gauche de chaque écran, « Demander à René », ou avec <kbd>⌘</kbd> <kbd>K</kbd> (<kbd>Ctrl</kbd> <kbd>K</kbd> sous Windows et Linux). Elle répond à des questions sur les mêmes données, chaque source à un clic, propose des modifications qui ne s'appliquent que quand la PO dit « oui », et rédige des stories. Elle reste ouverte quand la PO passe d'un écran à l'autre, et ne recouvre jamais le panneau latéral. Le contexte de René est ce que la PO a ouvert : l'objet affiché dans le panneau latéral est celui auquel René rattache une question. Quand René tourne sur le modèle auto-hébergé, il salue la PO par son nom ; sur un modèle cloud, il ne le fait pas, car le nom n'y est jamais envoyé. Voir [René, l'assistant](/fr/assistant/).

## Ce qui reste en français, ce qui suit le sélecteur

Les libellés du produit suivent le menu de langue : français par défaut, anglais sur demande. Ce que René écrit reste en français dans les deux langues : les noms des thèmes, les titres des demandes, les lectures, les explications, les stories et les réponses de la conversation. Les messages des clients s'affichent tels qu'ils ont été écrits. Les dates et les nombres suivent la langue de l'interface.

La démo est fictive : Cadenza, ses comptes, ses retours et le projet Plane sont inventés, et la démo tourne sur une horloge figée, si bien que « les 14 derniers jours » désignent les mêmes jours à chaque exécution.

## À lire aussi

- [Lire un écran](/fr/app/reading-a-screen/) : le violet, les pastilles, les ids de preuve et les raccourcis communs à tous les écrans.
- [Le panneau latéral](/fr/app/side-panel/) : le panneau qui ouvre chaque objet de la chaîne.
- [Vos modifications et celles de René](/fr/app/your-edits/) : les deux couleurs, la modification marquée, « C'est fait » et « Annuler ».
- [René au travail](/fr/app/rene-at-work/) : ce que les écrans montrent pendant qu'un traitement travaille.
- [Bugs et fiches de bug](/fr/app/bugs/) : d'un bug dans le plan à un élément de travail dans Plane.
- [Se connecter](/fr/app/signing-in/) : la page de connexion, les sessions et les rôles.
- [René, l'assistant](/fr/assistant/) : la fenêtre de discussion, les compétences et les propositions.
- [La méthode de René](/fr/method/) : chaque règle que René applique, avec un exemple chiffré.
