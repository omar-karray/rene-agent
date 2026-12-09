---
title: "PRD : Portail client"
book: PRD
slug: prd-portail-client
tags: [prd, portail client, clients, partage, agences, livré]
sources: [BL-29, BL-30, product.client_portal, product.reporting, release 4.12, release 4.13, strategy.KR2.2, strategy.north_star_metric]
---

# PRD : Portail client

## Portail client : en-tête

- **Fonctionnalité** : Portail client : partager l'avancement d'un projet par lien
- **Élément de backlog** : BL-29
- **Module** : Portail client
- **Statut** : livré en version 4.13, après une bêta ouverte en version 4.12
- **Estimation** : 8 points
- **Priorité** : haute
- **Objectif rattaché** : O2, Garder nos clients TPE / PME ; résultat clé KR2.2 (faire passer le NPS des agences de
  31 à 40)

## Portail client : problème

Les équipes qui travaillent pour des clients doivent leur rendre compte régulièrement de l'avancement. Cadenza ne
propose pas de rapport client prêt à envoyer : les équipes recopient l'état du projet dans un tableur ou un e-mail,
à partir de l'export CSV des tableaux de bord, et le client n'a aucun moyen de consulter lui-même où en est son
projet entre deux points. Chaque question du client (« où en est la maquette ? ») devient un échange d'e-mails.

## Portail client : utilisateurs

- La cheffe de projet en agence, en studio ou en cabinet, qui ouvre le portail à son client et choisit ce qu'il voit.
  Usage attendu : activation une fois par projet, puis sélection des tâches à chaque étape importante.
- Le client externe, sans compte Cadenza, qui consulte le portail quand il le souhaite, en général avant un point
  d'avancement.

## Portail client : périmètre

- Activation du portail par projet, par un responsable du projet ou un administrateur de l'espace de travail.
- Lien secret, révocable ; un nouveau lien remplace l'ancien ; date d'expiration facultative.
- Contenu affiché : part des tâches terminées, jalons avec leur date et leur état, tâches cochées « Visible dans le
  portail » avec leur titre, leur statut et leur échéance.
- Offres Team, Business et Enterprise.

## Portail client : hors périmètre

- Validation d'un livrable ou commentaire par le client (BL-30, sujet suivant).
- Vue Gantt ou frise dans le portail, et export du portail en document.
- Plusieurs liens par projet avec des contenus différents selon l'interlocuteur.
- Personnalisation aux couleurs de l'agence.
- Affichage des commentaires, des pièces jointes, des responsables ou des étiquettes.

## Portail client : user story

**En tant que** cheffe de projet en agence, **je veux** partager avec mon client un lien vers l'avancement de son
projet, limité aux tâches que je choisis, **afin qu'il** suive son projet sans attendre mon point hebdomadaire.

## Portail client : critères d'acceptation

1. **Étant donné** un projet dont le portail est activé, **quand** je copie le lien de partage depuis les paramètres
   du projet, **alors** toute personne qui ouvre ce lien voit l'avancement, les jalons et les tâches cochées « Visible
   dans le portail », sans se connecter.
2. **Étant donné** une tâche non cochée « Visible dans le portail », **quand** le client ouvre le portail, **alors**
   la tâche n'y apparaît pas.
3. **Étant donné** une tâche visible dans le portail, **quand** le client l'affiche, **alors** il voit son titre, son
   statut et son échéance, et jamais ses commentaires, ses pièces jointes, ses responsables ni ses étiquettes.
4. **Étant donné** un lien de partage, **quand** je génère un nouveau lien ou que la date d'expiration est passée,
   **alors** l'ancien lien affiche une page « Ce lien n'est plus valide ».

## Portail client : indicateurs de succès

- Part des espaces de travail Team, Business et Enterprise qui ont au moins un portail actif.
- Nombre d'ouvertures du portail par des clients, par semaine.
- NPS des agences (KR2.2), mesuré au trimestre.

## Portail client : risques et dépendances

- Confidentialité : le portail est accessible sans compte ; tout ce qui n'est pas explicitement sélectionné doit
  rester invisible. C'est le premier critère de recette.
- Attentes des clients : une fois le portail ouvert, les clients demanderont à valider ou à commenter (BL-30).
- Le portail ne remplace pas un document à envoyer : la limite « Pas de rapport client prêt à envoyer » n'est levée
  qu'en partie.

## Portail client : suivi après livraison

Bêta ouverte en version 4.12, livré pour tous en version 4.13 avec la date d'expiration des liens. Suite prévue :
validation des livrables et commentaires du client (BL-30, dans le backlog). Les retours clients reçus depuis la bêta
sont à compléter par le Product Owner.
