---
title: "Réglages et état du système"
description: "L'écran « Réglages » et la page d'état du système : choisir le modèle de discussion, la langue et le thème, et lire les contrôles de santé."
sidebar:
  order: 130
---

<!-- to write: opening paragraph: what this page answers and who it is for (PO) -->

## Réglages

<!-- to write: the chat model per browser, language, theme -->

## État du système

<!-- to write: overall, each check, what to do when red -->

## Les menus de l'en-tête

<!-- to write: language, theme, account -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

Deux pages sont hors de la chaîne des écrans, dans la barre du haut : la pastille du modèle ouvre « État du
système », et la roue dentée ouvre « Réglages ». À côté, deux menus : « Langue », Français ou English, et « Thème »,
« Clair », « Sombre » ou « Système ».

#### La pastille du modèle

La pastille de la barre du haut dit quel modèle répond en ce moment, avec un point de santé : « Local · gemma-4… »
sur un écran large, le point seul sur un écran étroit. Un problème fait passer ses mots en rouge (« injoignable »,
« modèle absent »), et quand l'API de René elle-même ne répond pas, elle affiche « API injoignable ». La démo dépend du
modèle : le PO voit d'un coup d'œil s'il est là. Un clic ouvre l'état du système.

#### État du système

« Les services dont René dépend, vérifiés toutes les 15 secondes. Si un écran ne répond plus, voyez ici quel service
est en cause. »

En haut, un état d'ensemble :

| État | Ce qu'il veut dire, comme la page le dit |
|---|---|
| « Tout fonctionne » | Tous les services répondent normalement. |
| « Fonctionnement dégradé » | Un service répond mal ou un service optionnel est arrêté ; l'essentiel reste utilisable. |
| « Service indisponible » | Un service indispensable ne répond pas : René ne peut pas fonctionner normalement. |

Puis une ligne par service, avec son état (« Opérationnel », « Dégradé », « En panne », « Désactivé »), son temps de
réponse et un détail, et s'il est « Indispensable » ou « Optionnel » :

| Service | Ce qui en dépend |
|---|---|
| « Base de données » | Tout ce que René sait : retours, demandes, scores, stories, conversations |
| « Stockage » | L'archive des retours bruts et les exports |
| « Messagerie (Mailpit) » | Le canal e-mail et le digest |
| « Backlog (Plane) » | La colonne backlog de « Flux », le rapprochement, et l'envoi des stories validées |
| « Modèle local (LM Studio) » | Chaque lecture, jugement, story et réponse, tant que c'est le modèle actif |
| « Modèle cloud (Mistral) » | Rien aujourd'hui : verrouillé |
| « Rejeu des réponses » | Rien aujourd'hui : aucune réponse enregistrée |

Dans la pile de démo aujourd'hui, la base de données, le stockage et le modèle actif sont indispensables ; Plane et
le serveur d'e-mail sont optionnels, c'est pourquoi « Flux » montre toujours les retours quand Plane est arrêté.
« Vérifier maintenant » lance les vérifications tout de suite, et la page affiche le modèle actif, la version de l'API
et l'heure de la dernière vérification. Si une vérification échoue, les résultats précédents restent affichés avec une
note ; si l'API de René est injoignable, la page affiche « Impossible de joindre l'API de René » et se remplit dès
qu'elle répond.

#### Réglages

« Le modèle qui répond et le stockage utilisé. Un changement s'applique tout de suite, sans redémarrage, jusqu'au
prochain redémarrage de l'API. » Chaque option montre son état en direct, à droite.

##### Modèle

« Le modèle qui lit les retours, juge l'impact et rédige les stories. » Un seul choix pour tout René : analyse,
priorisation, stories et conversation.

| Option | Ce que c'est | État aujourd'hui |
|---|---|---|
| « Local · LM Studio » | « Sur notre machine : aucune donnée ne sort. » Un modèle à poids ouverts sur un serveur de modèles auto-hébergé | Actif, « Répond », avec son temps de réponse |
| « Mistral (cloud) » | « API Mistral : utilisable une fois le masquage des données personnelles en place. » | « Verrouillé » |
| « Rejeu » | « Réponses enregistrées : aucun modèle n'est appelé (repli de démo). » | Affiche le nombre de réponses enregistrées |

Choisir le modèle cloud est refusé, et la page dit pourquoi : « Mistral est verrouillé : il le restera tant que le
masquage des données personnelles n'est pas en place. Le modèle actif n'a pas changé. » Les retours clients
contiennent des noms et des coordonnées ; rien n'en part vers un modèle cloud avant d'être pseudonymisé. Le rejeu sert
des réponses enregistrées à l'avance : il ne peut pas tenir une conversation, et la conversation le dit.

Le même choix se trouve dans la fenêtre de René, dans le menu sous la saisie : il change le modèle de tout René, pas
seulement celui de la conversation.

##### Stockage

« Où René archive les retours bruts et les exports. »

| Option | Ce que c'est |
|---|---|
| « S3 (silo) » | « Le stockage objet partagé avec Plane. » |
| « Local » | « Un dossier du serveur de l'API : le repli si S3 ne répond plus. » |

##### Santé

En bas, la santé d'ensemble tirée de l'état du système, avec « Voir le détail de chaque service ».

#### Langue

Le produit parle français par défaut ; « Langue », dans la barre du haut, passe tous les écrans en anglais, et le
choix est mémorisé. Ce que René écrit, lectures, explications, stories et réponses, reste en français dans les deux
langues, comme les retours clients dont il vient. La console de développement est en anglais seulement
([Console](/fr/console/)).
