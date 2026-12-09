---
title: "La fenêtre de discussion"
description: "Comment ouvrir, dimensionner, déplacer la fenêtre de discussion et y chercher, et ses raccourcis clavier."
sidebar:
  order: 20
---

La discussion avec René est une fenêtre unique qui suit la PO d'un écran à l'autre. Cette page décrit la fenêtre elle-même : comment elle s'ouvre, ses quatre tailles, comment on la déplace, les boutons de son en-tête, les fils et l'historique, les avis de traitements terminés, la ligne sous la zone de saisie et tous les raccourcis clavier. Comment poser une question est sur [Poser une question à René](/fr/assistant/asking/). Un **fil** est une conversation avec René, conservée avec ses messages ; la fenêtre montre un fil à la fois.

<img src="/screens/fr/light/chat-window.png" alt="La fenêtre de discussion de René, avec une réponse qui cite des identifiants de retours et un thème." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/fr/dark/chat-window.png" alt="La fenêtre de discussion de René, avec une réponse qui cite des identifiants de retours et un thème." class="light:sl-hidden" loading="lazy" />

## Ouvrir René

À la première visite, René s'ouvre ancré à gauche, à côté de la page (voir « Ancrée » plus bas). Réduite, la discussion est une pastille en bas à gauche de l'écran. Au repos, elle affiche « Demander à René » avec son raccourci, « ⌘K » sur Mac et « Ctrl K » ailleurs ; l'infobulle dit « Ouvrir ou réduire : ⌘K ». Quand une conversation est en cours, la pastille affiche « René · » suivi du titre du fil (coupé à la largeur de la pastille ; le titre entier s'affiche au survol), pour que la PO voie quel fil elle rouvre.

La pastille a deux autres états : « Réponse en cours… » avec un point violet qui pulse pendant que René écrit, et « Nouvelle réponse » avec un point quand une réponse est arrivée alors que la fenêtre était réduite.

- Cliquez sur la pastille pour ouvrir la fenêtre, ou tapez <kbd>⌘</kbd> <kbd>K</kbd> (<kbd>Ctrl</kbd> <kbd>K</kbd> sous Windows et Linux) n'importe où dans l'application. Le raccourci remplace celui du navigateur et place le curseur dans la zone de saisie.
- Fenêtre ouverte et curseur dedans, le même raccourci la réduit en pastille. Fenêtre ouverte et curseur ailleurs, il place le curseur dans la zone de saisie.
- La pastille se déplace n'importe où à l'écran : appuyez dessus et bougez de plus de quelques pixels (un déplacement plus court est un clic, qui ouvre la fenêtre), ou donnez-lui le focus et utilisez les flèches (« Flèches du clavier pour déplacer la pastille »). Elle reste dans l'écran et, tant que le panneau latéral est ouvert, à sa gauche.

L'état de la fenêtre (ouverte ou réduite, flottante ou ancrée, taille, position, position de la pastille) est mémorisé par navigateur : après la première visite, René s'ouvre comme la PO l'a laissé. Le fil ouvert l'est aussi : un rechargement ramène la même conversation, et une réponse en cours d'écriture continue pendant que la PO change d'écran.

## Tailles de la fenêtre

La fenêtre a quatre tailles.

| Taille | Ce que c'est |
|---|---|
| Pastille (bandeau) | L'état réduit : une pastille, en bas à gauche jusqu'à ce que la PO la déplace. |
| Ouverte, flottante | Une fenêtre de 420 × 620 pixels par défaut, en bas à gauche, qu'on peut déplacer et redimensionner. |
| Grande | « Agrandir » : 720 pixels de large et 85 % de la hauteur de l'écran, avec sa propre position. « Taille normale » revient à la taille et à la place flottantes. |
| Ancrée | « Ancrer à gauche » : un panneau pleine hauteur à gauche, sous la barre du haut, qui repousse la page vers la droite pour ne rien recouvrir. « Fenêtre flottante » la détache. |

Sous 640 pixels de large, la fenêtre ouverte est une feuille pleine largeur en bas de l'écran ; elle n'y est jamais ancrée, et elle se referme quand la PO ouvre quelque chose dans la page.

Pour changer la taille, tirez les bords de la fenêtre flottante (le curseur indique la direction), ou donnez le focus à la poignée « Redimensionner la fenêtre (flèches du clavier) » et appuyez sur les flèches : 24 pixels par pas, quatre fois plus avec <kbd>Maj</kbd>. Redimensionner une grande fenêtre en fait une fenêtre normale à la nouvelle taille. Une fenêtre flottante mesure au moins 360 × 420 pixels et reste toujours dans l'écran. Le panneau ancré mesure au moins 360 pixels de large et au plus 45 % de l'écran ; tirez son bord droit ou donnez le focus à « Largeur du panneau (flèches du clavier) » et utilisez <kbd>←</kbd> <kbd>→</kbd>, <kbd>Début</kbd> pour la largeur minimale et <kbd>Fin</kbd> pour la maximale.

Pour déplacer une fenêtre flottante, tirez son en-tête (ailleurs que sur un bouton), tirez la poignée à sa gauche, ou donnez le focus à la poignée « Déplacer la fenêtre (flèches du clavier) » et utilisez les flèches.

Le panneau latéral s'ouvre au bord droit et ne déplace, ne réduit ni ne masque la fenêtre : la fenêtre reste au-dessus, là où la PO l'a mise, sa place par défaut en bas à gauche reste dégagée, et la pastille se tient à gauche du panneau tant qu'il est ouvert. La fenêtre reste ouverte et garde son fil quand la PO change d'écran. Une fenêtre réduite grandit depuis la pastille et s'y replie.

L'en-tête contient, de gauche à droite, la poignée (fenêtre flottante seulement), le titre « René » (suivi du titre du fil dès qu'il y en a un ; le titre entier est dans l'infobulle) et ces boutons :

| Bouton | Ce qu'il fait |
|---|---|
| « Conversations précédentes » | Ouvre l'historique (section suivante). |
| « Nouvelle conversation » | Démarre un fil vide. Désactivé pendant qu'une réponse s'écrit : « Arrêtez la réponse en cours avant d'ouvrir une nouvelle conversation. » |
| « Ancrer à gauche » / « Fenêtre flottante » | Ancre ou détache la fenêtre. |
| « Agrandir » / « Taille normale » | La grande taille, et le retour (fenêtre flottante seulement). |
| « Réduire » | Réduit la fenêtre en pastille. |

Un petit bouton à côté du titre, « Copier l'identifiant de la conversation » (confirmé par « Identifiant copié »), copie l'identifiant du fil, que la console développeur utilise pour retrouver le même fil.

## Fils et historique

« Conversations précédentes » ouvre la liste « Conversations », qui remplace la vue du fil jusqu'à sa fermeture (« Fermer les conversations »).

- La liste est groupée en « Aujourd'hui », « Hier », « Cette semaine » et « Plus ancien ». Chaque ligne montre le titre, le nombre d'échanges (« 3 échanges ») et, pour le fil ouvert, la marque « Conversation ouverte ». Un fil commencé dans la console développeur porte l'étiquette « console » (« Commencée dans la console de développement »).
- « Rechercher une conversation » filtre la liste pendant la frappe (la casse et les accents ne comptent pas) ; sans résultat, elle dit « Aucune conversation ne contient « … ». » Un historique vide dit « Aucune conversation pour l'instant. » Pendant le chargement : « Chargement des conversations… » ; en cas d'échec : « Les conversations ne peuvent pas être chargées. »
- Un clic, ou <kbd>Entrée</kbd>, ouvre un fil avec ses messages et les cartes qu'il contenait.
- « Renommer » change le titre : saisissez le nouveau titre (« Titre de la conversation ») puis <kbd>Entrée</kbd> pour enregistrer ou <kbd>Échap</kbd> pour annuler (« Entrée pour enregistrer, Échap pour annuler »). Le titre d'un fil est sa première question, raccourcie, tant que la PO ne le renomme pas.
- « Supprimer » demande confirmation : « Supprimer cette conversation ? Son texte est effacé partout. » La réponse est « Supprimer » ou « Annuler ». La suppression efface vraiment le fil ; elle ne s'annule pas. Pendant qu'une réponse s'écrit, elle est refusée : « Arrêtez la réponse en cours avant de supprimer cette conversation. »
- Quand une action échoue, la liste dit « L'action a échoué : » suivi de la raison.

## Avis d'exécution

Quand un traitement du pipeline se termine alors qu'une conversation est ouverte, la fenêtre affiche une petite puce écrite par le code, jamais par René : un **avis d'exécution**. Trois avis au plus sont gardés, le plus récent en dernier, dans une zone nommée « Traitements terminés ». Les puces disent :

| Traitement | Terminé | En échec | Interrompu |
|---|---|---|---|
| Ingestion | « Retours ingérés » | « Ingestion en échec » | « Ingestion interrompue » |
| Analyse | « Analyse terminée » | « Analyse en échec » | « Analyse interrompue » |
| Priorisation | « Classement mis à jour » | « Priorisation en échec » | « Priorisation interrompue » |

Une puce est suivie de « voir ». Un clic envoie à René une question toute prête, par exemple « L'analyse RUN-<n> est terminée : quoi de neuf ? » ; l'infobulle est « Demander à René : « … » ». René ne démarre jamais un tour de lui-même : un avis attend seulement ce clic. Un clic est refusé pendant qu'une réponse s'écrit (« Attendez la fin de la réponse en cours. »). « Masquer cet avis » retire une puce. Une nouvelle conversation commence sans avis, et les avis ne sont pas enregistrés dans le fil.

## La zone de saisie et la ligne en dessous

Le champ dit « Posez une question à René… » ; la ligne en dessous commence par les deux raccourcis qu'il ouvre : « @ un objet · / une compétence ». Un fil neuf et vide affiche « Posez vos questions sur les retours clients, le classement, les bugs ou une story. Chaque chiffre vient des données, chaque source s'ouvre d'un clic. » et les suggestions de l'écran ([Poser une question à René](/fr/assistant/asking/#les-suggestions-de-départ)). Un message fait 2 000 caractères au plus.

- « Envoyer » envoie le message ; « Envoi… » s'affiche pendant l'envoi. Pendant que René écrit, le bouton devient « Arrêter la réponse ».
- Pendant une réponse, la fenêtre affiche sa phase : « En attente du modèle : il termine une autre demande… », « Réflexion… », « Consultation des données… », « Rédaction de la réponse… », puis « Vérification des chiffres… ». Une story en cours de rédaction affiche « Rédaction de la story… » avec ses étapes (« lecture de la demande », « premier jet », « relecture INVEST », « correction », « estimation »).
- Le texte de la réponse apparaît comme un brouillon pendant que le code le vérifie : « Vérification… ». Si la première version échoue à la vérification, la fenêtre dit « La première version n'a pas passé la vérification : René la corrige. »
- Une réponse interrompue dit « Réponse interrompue. » ; une réponse en échec « La réponse a échoué. » avec « Réessayer » et, replié, « Détail technique ».
- « Copier la réponse » copie une réponse (« Copié » confirme).

Sous le champ, une ligne discrète montre le modèle qui répond et les jetons de la dernière réponse :

- « Modèle : <nom>. Changer de modèle » ouvre « Modèle de la conversation ». Le choix ne vaut que pour les conversations de la PO avec René, dans ce navigateur ; l'analyse, la priorisation et les stories suivent chacune le modèle choisi pour elles dans la console. L'entrée par défaut dit « Par défaut (<fournisseur>) » avec « Choisi dans la console ». Une entrée peut être verrouillée : « Verrouillé tant que les données ne sont pas pseudonymisées » (le fournisseur cloud est bloqué tant que les données personnelles ne sont pas masquées), ou « Aucune clé d'API sur le serveur ».
- « 1,8 k jetons » avec un anneau qui se remplit à mesure que la fenêtre de contexte du modèle se remplit. L'infobulle donne la dernière réponse (« Dernière réponse » : jetons en entrée et en sortie, nombre d'appels au modèle, la fenêtre utilisée sur sa taille avec un pourcentage) et toute la conversation (« Conversation » : total de jetons sur le nombre de réponses), et dit « Comptés par le fournisseur du modèle, jamais estimés. » Le compteur apparaît dès que la première réponse est terminée.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Les quatre états de la fenêtre de discussion
  accDescr: La discussion est une pastille, qu'on ouvre d'un clic ou avec le raccourci. Ouverte, c'est une fenêtre flottante, qu'on peut agrandir ou ancrer à gauche en panneau. Le bouton Réduire ramène chaque état ouvert à la pastille.
  pill[Pastille]
  floating[Fenêtre flottante<br/>420 sur 620]
  large[Grande fenêtre<br/>720 de large]
  docked[Panneau ancré<br/>à gauche]
  pill -- clic ou raccourci --> floating
  floating -- Agrandir --> large
  large -- Taille normale --> floating
  floating -- Ancrer à gauche --> docked
  docked -- Fenêtre flottante --> floating
  floating -- Réduire --> pill
  large -- Réduire --> pill
  docked -- Réduire --> pill
  class pill,floating,large,docked step
```

<figcaption>La PO choisit l'état ; la fenêtre le garde d'une page à l'autre et d'un rechargement à l'autre.</figcaption>
</figure>

## Clavier

Les raccourcis de toute l'application sont listés sur [Lire un écran](/fr/app/reading-a-screen/#raccourcis-clavier). Ceux de la discussion :

| Touches | Où | Ce qu'elles font |
|---|---|---|
| <kbd>⌘</kbd> <kbd>K</kbd> / <kbd>Ctrl</kbd> <kbd>K</kbd> | Partout | Ouvrir la fenêtre et placer le curseur dans la saisie ; depuis l'intérieur de la fenêtre ouverte, la réduire. |
| <kbd>Entrée</kbd> | Saisie | Envoyer le message. |
| <kbd>Maj</kbd> <kbd>Entrée</kbd> | Saisie | Aller à la ligne. |
| <kbd>Échap</kbd> | Dans la fenêtre | Arrêter la réponse en cours d'écriture ; sans réponse en cours, réduire la fenêtre en pastille. |
| <kbd>↑</kbd> <kbd>↓</kbd> <kbd>Entrée</kbd> <kbd>Tab</kbd> <kbd>Échap</kbd> | Sélecteur `@`, menu `/` | Choisir, insérer, fermer ([Poser une question à René](/fr/assistant/asking/#mentionner-un-objet), [Les compétences](/fr/assistant/skills/)). |
| Flèches | Poignée, poignée de taille ou pastille ayant le focus | Déplacer la fenêtre ou la pastille, ou redimensionner la fenêtre, 24 pixels par pas, quatre fois plus avec <kbd>Maj</kbd>. |
| <kbd>←</kbd> <kbd>→</kbd> <kbd>Début</kbd> <kbd>Fin</kbd> | Bord du panneau ancré ayant le focus | Changer sa largeur ; la plus étroite et la plus large. |
| <kbd>↑</kbd> <kbd>↓</kbd> <kbd>Entrée</kbd> <kbd>Échap</kbd> | Historique | Parcourir les lignes (« Flèches pour parcourir, Entrée pour ouvrir, Échap pour fermer »), ouvrir un fil, fermer l'historique. |
| <kbd>Entrée</kbd> <kbd>Échap</kbd> | Renommer un fil | Enregistrer, annuler. |

L'indication sous la saisie dit la même chose, après les deux raccourcis : « @ un objet · / une compétence · Entrée pour envoyer · Maj+Entrée pour aller à la ligne · Échap pour arrêter ou réduire ». Dans une fenêtre étroite, elle est coupée à la fin ; la ligne entière s'affiche au survol.

## À lire aussi

- [Poser une question à René](/fr/assistant/asking/) : la barre de sujet, le sélecteur `@`, ce que René lit et comment une réponse est vérifiée.
- [Les propositions : « oui » / « non »](/fr/assistant/proposals/) : les cartes qui apparaissent dans le fil.
- [Les compétences](/fr/assistant/skills/) : le menu `/` et la barre de compétence.
- [Lire un écran](/fr/app/reading-a-screen/) : les raccourcis de toute l'application.
