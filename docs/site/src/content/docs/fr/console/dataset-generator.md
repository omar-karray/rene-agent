---
title: "Générateur de jeu de données"
description: "Comment la console génère des retours de démonstration : ce qu'elle produit, ses paramètres et où va le résultat."
sidebar:
  order: 140
---

<!-- to write: opening paragraph: what this page answers and who it is for (console user, developer) -->

## Ce qu'il génère

<!-- to write: output -->

## Paramètres

<!-- to write: list -->

## Où va le résultat

<!-- to write: folder -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

L'écran « Generate » (`/console/generate`) fait grandir les données à la demande : il rédige des retours clients
**fictifs** pour Cadenza, le propriétaire relit chaque élément, et ceux qu'il accepte partent dans les canaux que René
collecte, comme les enverraient des clients. C'est un outil de développement hors de René
([ADR-050](/fr/core/)) : René ne l'appelle jamais, il ne lit jamais la base de René, et rien de ce que fait
René n'en dépend. Le jeu de données figé n'est jamais touché, et ses évaluations ne bougent donc pas.

#### Pourquoi le modèle cloud, et pourquoi c'est sans risque ici

Le générateur écrit avec le modèle cloud, que le formulaire affiche (« writes with … »). C'est permis parce que rien
de réel n'est jamais envoyé : une garde devant le client n'admet que des morceaux du **canon** (les fichiers du monde
fictif, le wiki de Cadenza, le guide d'écriture), des jetons courts (identifiants, nombres, dates), les propres
réponses du passage, et la consigne du propriétaire. Tout autre texte, un retour de la base de données par exemple,
est refusé avant qu'un octet ne quitte la machine ; les adresses e-mail et les numéros de téléphone sont effacés
malgré tout. L'agent de René, lui, refuse toujours le modèle cloud tant que les données personnelles ne sont pas
masquées, et un test le prouve. Code : `api/app/seedgen/guard.py`.

#### Le formulaire

« New batch » demande :

| Champ | Bornes | Ce qu'il fixe |
|---|---|---|
| « Items » | 1 à 30 | Combien d'éléments écrire |
| « Injections » | 0 à 5 | Combien portent une instruction adressée à une IA (matière de test contre l'injection de prompt, étiquetée comme telle) |
| « Window » | 1 à 56 jours | Jusqu'où, avant l'horloge de la démo, les éléments sont datés |
| « Seed » | un nombre, ou un tirage au hasard | Même graine, mêmes réglages, même canon : le même plan, élément pour élément |
| « New companies » | 0 à 100 % | La part des éléments venant d'entreprises inventées (avec des domaines `.test`) |
| « Channels » | des poids, ou le mélange du jeu de données | E-mail, intake Plane, commentaire Plane, in-app |
| « Kinds » | des poids, ou le mélange du jeu de données | Bug, demande de fonctionnalité, UX, question, éloge, risque de départ |
| « Focus modules » | aucun ou plusieurs | Les modules de Cadenza dont parlent les éléments ; aucun veut dire tous |
| « Instruction » | facultative, 500 caractères au plus | Oriente la formulation (voir plus bas) |

**Le code planifie, le modèle écrit.** À partir de la graine, le code décide de tout ce qui se compte pour chaque
élément : canal, type, module, compte (un compte existant ou une nouvelle entreprise), auteur, date et heure, longueur,
sentiment, urgence, et s'il porte une injection. Les mélanges sont distribués exactement (« 40 % d'e-mails » sur 10
éléments donne 4 e-mails). Le modèle n'écrit que les mots : le texte et son objet, un auteur inventé quand le plan en
demande un, le besoin en une phrase, l'élément du backlog qui le couvre. Les étiquettes viennent du plan, jamais du
modèle.

**La consigne** est une phrase facultative, en français, qui oriente ce que le modèle écrit (« des retours qui
mélangent plusieurs demandes »). Elle ne change jamais ce que le code a planifié : comptes, types, canaux et
étiquettes viennent des mélanges et des modules. Elle est refusée si elle contient une adresse e-mail, un lien ou un
numéro de téléphone, puisque les données sont fictives et que le prompt part vers le cloud. Elle est enregistrée avec
les réglages du lot et affichée sur le lot. Code : `api/app/core/instruction.py`.

#### Le passage

« Generate N items » lance un passage en arrière-plan, suivi en direct étape par étape : `plan` (code), `context`
(code : la page du wiki et le backlog du module de chaque élément, la persona de l'auteur), `invent_companies`
(modèle, seulement quand le plan demande de nouvelles entreprises), `draft` (modèle, un appel par élément), `check`
(code), `write` (code). Une seule génération tourne à la fois ; sans modèle cloud configuré, le formulaire le dit et
ne peut pas démarrer.

Les **vérifications** refusent un brouillon qui n'est pas en français, sort de sa fourchette de longueur, porte le nom
d'une vraie entreprise ou d'un vrai produit, une adresse hors de `.test`, un lien ou un numéro de téléphone, touche un
sujet réservé aux signaux plantés de la démo, porte une injection là où aucune n'était prévue (ou n'en porte pas là où
il en fallait une), ou répète un texte du jeu figé ou d'un lot précédent (comparé localement ; ces textes ne sont
jamais envoyés). Un brouillon refusé retourne une fois au modèle avec les raisons ; refusé deux fois, il est écarté et
le lot dit pourquoi.

#### Relire et déposer

Chaque lot est un fichier YAML (`seed/generated/<batch>.yaml`) qui contient tout pour le juger et le reproduire : les
réglages et la graine, le modèle et les versions des prompts, la consommation de tokens, les nouveaux comptes, chaque
élément avec ses étiquettes, les éléments écartés, et l'état de la relecture. Une page rechargée le relit. Chaque
identifiant porte l'étiquette du lot (éléments `GEN-…`, comptes `GACC-…`), si bien qu'un élément généré se reconnaît
partout.

La liste de relecture montre chaque élément avec son plan (issue attendue, module, compte, segment, auteur, date,
sentiment et urgence, nombre de mots, élément du backlog correspondant) et le besoin écrit par le modèle. Pour chaque
élément :

- « Accept », « Reject », ou « Edit » (objet et corps ; l'enregistrement relance les vérifications, et ce qu'elles
  trouvent s'affiche en avertissement). Chaque clic est enregistré dans le fichier du lot.
- Un élément déjà déposé est verrouillé : le fichier doit continuer de dire ce qui a été envoyé.

« Load accepted » demande confirmation, puis envoie chaque élément accepté par les mêmes portes que le seed : les
nouveaux comptes dans notre base d'abord, un e-mail à la boîte du support, un ticket d'intake Plane ou un commentaire
sous son élément du backlog, un dépôt in-app, chacun marqué `cadenza-generated`. Le dépôt est idempotent (ce qui est
déjà là est gardé) et refusé tant qu'une génération, un dépôt, une ingestion, une analyse ou une priorisation tourne.
Il reste à lancer **« Ingest »** depuis la page [Passages](/fr/console/runs/), et les nouveaux éléments entrent dans le
pipeline de René comme n'importe quel retour.

Code : `api/app/seedgen/` (le graphe, le plan, les vérifications, le dépôt), `web/app/console/generate/`.
