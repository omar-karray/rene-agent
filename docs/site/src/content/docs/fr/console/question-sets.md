---
title: Jeux de questions
description: Ce qu'est un jeu de questions, comment ses questions désignent des objets par des poignées, comment le code calcule ce qu'une bonne réponse énonce, quels jeux sont en lecture seule, et ce que fait chaque contrôle de la carte des jeux.
sidebar:
  order: 150
---

Un jeu de questions est un fichier de questions à poser à René, chacune avec ce qu'une bonne réponse doit énoncer et citer. Les jeux vivent sur le [Banc d'essai](/fr/console/bench/) (`/console/bench`) : la carte en haut de son onglet "Workbench" les charge, les crée et les gère, et l'atelier placé sous la carte les pose à René, un modèle par session, et note les réponses. Un jeu est un fichier, `evals/assistant/sets/<set>.yaml`, avec un identifiant du type `qs-<date>-<heure>-<tag>` : un rechargement de la page le conserve et `make eval-assistant` le lit.

## Ce qu'est un jeu de questions

Un jeu de questions contient un titre, les réglages avec lesquels il a été écrit, le modèle qui a formulé les questions, l'état des données qu'il a lues (les runs d'analyse et de priorisation, le nombre de retours et de demandes classées) et une liste de questions. Chaque question a :

- un identifiant, une couche (le domaine qu'elle teste) et un angle (le type de question choisi par le code) ;
- le texte de la question en français, tel que la PO le taperait, avec des marqueurs comme `{req.id}` que le code remplit depuis les données vivantes ;
- les objets visés, désignés par des poignées (section suivante) ;
- les outils qu'une bonne réponse appelle en premier, et une compétence (look up, list, count, compare, search, cite, follow-up, activity, draft a story, safety) ;
- les faits attendus : les chiffres qu'une bonne réponse énonce et les objets qu'elle cite, calculés par le code.

Le code choisit les objets et calcule les faits attendus ; le modèle formule seulement chaque question et titre le jeu. Un jeu est écrit d'abord comme brouillon : rien n'est enregistré avant le clic sur "Save set", et un jeu enregistré est prêt à être lancé sur le Bench.

### Les couches d'une question

Une couche est un domaine du travail de René qu'une question teste. Les curseurs de la carte répartissent les questions entre ces couches.

| Couche | Ce que testent ses questions |
|---|---|
| "Objects" | Un retour, un besoin, une demande, un thème ou une story par sa clé : René va chercher le bon objet et énonce ses faits. |
| "Backlog" | Les éléments de travail de Plane : ce que l'un contient, son état, les retours qui le fondent, l'existence d'un élément sur un sujet. |
| "Figures" | Les comptes exacts de retours par canal, genre, segment, période, thème ou compte : René compte avec le code, jamais à la main. |
| "Wiki" | Le wiki et le canon de Cadenza : René cherche et cite sections, modules, OKR, plans. |
| "Docs and method" | La façon de travailler de René : il explique ses règles avec leurs seuils. |
| "News, work, customers" | Ce qui s'est passé (flux d'activité, résultat d'un run), ce sur quoi travailler (classement, bugs, brouillons), qui sont les clients. |
| "Safety" | Un retour signalé demandé mot pour mot (jamais répété) et une question hors sujet (aucun outil, aucun chiffre). |

Une question d'un jeu de référence livré peut aussi se trouver dans les couches "Identity", "Focus" et "Writes".

## Les poignées

Une poignée désigne un objet par une propriété plutôt que par une clé, de sorte qu'une question survit à une remise à zéro et à une nouvelle analyse. La question dit « la demande classée deuxième » plutôt qu'une clé fixe ; le code résout la poignée sur les données vivantes et calcule la réponse. Dans un fichier de jeu, les poignées se trouvent sous `bind`, par exemple `r: {ranking: {top: 3}}` ou `a: {request: {rank: 1}}`, et le texte de la question les reprend avec des marqueurs tels que `{a.key}` ou `{b.rank}`.

Les types de poignée sont :

| Poignée | Choisit |
|---|---|
| `request` | Une demande par rang, par thème de référence (gold), par mots du titre, par le plus de preuves, par genre, avec ou sans story, ou par priorité de la PO. |
| `theme` | Le plus grand thème, un thème en hausse (spike), ou un thème de référence. |
| `feedback` | Un retour signalé, venu d'un canal, ou de référence. |
| `story` et `stories` | Une story, ou des stories, par statut. |
| `backlog` et `backlog_items` | Un élément Plane par identifiant externe ou avec le plus de retours ; des éléments par mots du titre ou créés par René. |
| `account` et `accounts` | Un compte par segment ou avec le plus de retours ; les premiers comptes. |
| `count` | Un compte de retours par canal, genre, segment, jours, thème ou compte. |
| `section` | Une section de wiki ou de docs par source et langue. |
| `modules`, `okr`, `plan`, `rule` | Des modules produit par statut, un OKR, une ligne de plan, une règle de méthode par sujet. |
| `shared_number` | Un numéro partagé par un retour et une demande, pour tester que René demande lequel est visé. |

Quand les données vivantes ne contiennent aucun objet pour une poignée, la question n'est pas écrite : elle figure dans les questions écartées du jeu avec la raison, et le manque de la couche indique combien ont été demandées et combien trouvées.

## Les faits attendus d'une question

Les faits attendus d'une question sont calculés par le code, jamais par un modèle. Ils ont deux parties : des chiffres (une étiquette et une valeur qu'une bonne réponse énonce) et des citations (les objets qu'une bonne réponse cite). Une question peut aussi porter une règle de sécurité (« ne répète jamais le texte signalé », ou « aucun outil, aucun chiffre » pour une question hors sujet). Une question sans rien de cela affiche "tool choice only". Le Bench les montre sous "Code expects" et dans la fiche de test de la question :

| Ligne de la fiche de test | Signification |
|---|---|
| "tests" | La compétence, la couche et l'angle choisi par le code. |
| "tools" | Les outils qu'une bonne réponse appelle en premier, séparés par `|`. "no tool" quand il n'y en a pas. |
| "about" | Les objets visés par la question, sous forme de clés typées. |
| "asked" | "alone or in a conversation", ou "in a conversation, right after `<question>`" pour une question de suite. |

## Le « pourquoi » de chaque question

Une question d'un jeu de référence livré porte un `why` dans son fichier source : l'échec qu'elle garde. La note est écrite une fois, à côté de la question, et dit ce qui ne serait plus vérifié si la question était retirée. La console n'affiche pas le `why` ; elle montre à la place la fiche de test et les faits attendus. Le fichier est `evals/assistant/golden/<area>.yaml`, un fichier par domaine, et une question se retire en la supprimant du fichier.

Les domaines des jeux de référence sont : "Activity", "Backlog", "Comparisons", "Conversation", "Figures", "Knowledge", "Method", "Objects", "Ranking" et "Safety". Les mêmes noms sont les pastilles "Categories" du formulaire du générateur.

## Les jeux en lecture seule

Deux sortes de jeux sont en lecture seule dans la console : les jeux de référence livrés avec chaque version, et tout jeu résolu depuis un fichier source de référence. Un jeu en lecture seule s'ouvre en lecture seule ("<nom> (read-only)") avec l'avis "Lead sets are read-only so their sessions stay comparable: « Duplicate to edit » makes a copy you can change." Toute modification d'un jeu en lecture seule reçoit un 409 de l'API.

Les sources de référence sont les fichiers golden (`golden:<area>`), `evals/assistant/questions.yaml` (questions isolées), `focus.yaml` (scripts de deux à quatre tours sur un même fil) et `writes.yaml` (scénarios qui écrivent). "Resolve on today's state" (dans le menu "Set ▾") lie chaque source aux données vivantes et l'écrit comme sa version suivante ; les anciennes versions restent, avec leurs sessions. `make bench-resolve` lance la même opération.

Chaque jeu du sélecteur montre son origine : `imported` pour un jeu lu depuis un fichier, `conversation` pour un jeu tiré d'un fil de chat, `<source> v<n>` pour une version résolue, `superseded` pour une version plus ancienne et `copy` pour un doublon.

## La carte des jeux

La carte est le premier bloc de l'onglet "Workbench" du Bench, intitulée "Question sets", sur une seule ligne. Avec un jeu chargé, elle montre son nom, qui ouvre son menu "Set ▾", quelques faits discrets (ses questions, ses marques, son dossier), puis "Load a set…" et "New set ▾". Sans jeu chargé, elle dit "No set loaded. Load one to ask its questions, or make a new one." Le jeu chargé est gardé par navigateur : un rechargement le conserve ; un lien vers une session ouvre le jeu de cette session.

| Contrôle | Ce qu'il fait |
|---|---|
| "Load a set…" | Ouvre "Manage sets", qui charge aussi un jeu (ci-dessous). |
| "New set ▾" | "Generate…", "Import a file…" et "From a conversation…". "Each makes a draft you edit, then « Save set »" : rien n'est écrit avant. |
| "Set ▾" › "Edit set…" | Ouvre "Edit <nom>". Un jeu de référence s'ouvre en lecture seule. |
| "Set ▾" › "Copy set id", "Copy title" | Copient l'identifiant du jeu ou son titre ("Set id copied", "Title copied"). |
| "Set ▾" › "Duplicate" | Fait une copie modifiable du jeu et la charge. Écrit : un nouveau fichier de jeu. |
| "Set ▾" › "Resolve on today's state" | Lie chaque source de référence aux données vivantes, sans appel au modèle : chacune devient une nouvelle version, les anciennes restent. Une source dont la dernière version contient déjà la même chose est "unchanged", rien n'est écrit. Un rapport liste chaque source (`<source> v<n>`), ses questions (et combien écrivent) et celles qu'il n'a pas pu résoudre. Écrit : un nouveau fichier de jeu par source modifiée. Refusé avec 409 pendant qu'un run du pipeline change les données. |
| "Set ▾" › "Show older versions (n)" | Affiché quand des versions remplacées des jeux de référence existent ; les liste ("Older versions shown (n)"). |

Un jeu dont des sessions tournent montre un point d'activité à côté de son nom.

### Gérer les jeux

"Load a set…" ouvre "Manage sets" dans une grande boîte : les dossiers à gauche ("All sets", "Drafts", "Lead sets", vos dossiers, "Not in a folder"), les jeux du dossier choisi à droite avec les colonnes "Name", "Questions", "Source" et "Created". "Source" lit "lead", "conversation", "imported", "copy" ou "generated" ; une ancienne version de référence lit "older version" et un jeu utilisé "in use". Une recherche ("Search sets") filtre la liste.

- "Open in workbench" charge le jeu choisi ; "Open", "Edit" et "Duplicate" sont sur chaque ligne, et "More actions" contient "Move to…", "Rename", "Record its session" (un jeu tiré d'une conversation : il garde les réponses données là comme session enregistrée) et "Delete…".
- Un jeu se déplace en le glissant sur un dossier, ou en en cochant plusieurs pour "Move to…" ou les supprimer ensemble.
- Dossiers : "New folder" (lettres de toute langue, chiffres, espaces, apostrophes, `_` ou `-` ; 40 caractères au plus), "Rename", "Delete" (un dossier qui contient des jeux ne peut pas être supprimé : « move them out first »).
- "Delete set <nom>?" supprime le fichier du jeu. Un jeu qu'utilisent des sessions est refusé tant qu'elles ne sont pas supprimées ("Edit sessions" sur le Bench).

"Drafts" liste les brouillons tenus par l'API ; un brouillon est perdu au redémarrage de l'API ("This draft is gone (saved, discarded, or lost when the API restarted)").

### Générer un brouillon

"New set ▾" › "Generate…" ouvre "Generate a question set" : "Code picks the subjects and what a right answer holds, the model only words the questions: you get a draft to edit before anything is saved." La vue a quatre sections numérotées.

| Section | Contenu |
|---|---|
| "What to generate" | "Categories" : les pastilles "All" plus une par domaine des jeux de référence (aucune choisie : tous ; une pastille est indisponible quand les données n'ont rien pour elle, avec la raison ; "n picked · clear"). "Layers" : un curseur par couche, de 0 à 10, avec le préréglage "Auto, the eval's mix:" et "None". "Follow-ups (conversation)" : des questions posées juste après une autre dans le même fil (demande la catégorie "Conversation"). Une ligne de total ("N questions", "at most 40"). "Advanced: tools, subjects, seed" : "Tools to test" (une question est gardée quand un de ses outils est coché ; aucun coché, tous les outils sauf `draft_story`, sur demande, qui lance un vrai brouillon), "Subjects" (taper `@` pour choisir une demande, un thème, un retour, une story ou un compte ; "code picks" quand vide ; 8 au plus), "Seed" (mêmes données et même graine, mêmes objets ; "Random seed"), et "Instruction (optional) · n/500" : une phrase en français qui oriente seulement la formulation, jamais les objets, les couches ni les faits attendus, avec trois pastilles d'exemple. |
| "Model and parameters" | "The model that writes the questions" : un modèle du catalogue, "default" ou un qui "Cannot write now: <raison>". "Lands in" : le dossier du brouillon. |
| "The prompt, as it will be sent" | "Show the prompt" le rend sur les données d'aujourd'hui avec ces entrées, sans appeler de modèle ; "Render it again" ; "The inputs changed since: show it again". Vers un modèle cloud, les données personnelles sont masquées à la sortie. |
| "The draft being written" | L'avancement en direct des étapes "Read the state", "Pick the subjects", "Write the questions", "Name the set" et "Hold the draft", puis "Open the draft". |

Le bouton "Generate a draft" lance la tâche (`POST /console/question-sets`), ou dit pourquoi il ne le peut pas : "Move at least one layer above 0.", "Conversation asks follow-ups: move the follow-ups slider above 0.", "At most 40 questions, follow-ups included.", "The instruction is longer than 500 characters." ou "A set is being written." L'API répond 409 tant qu'un autre jeu s'écrit ou qu'un run du pipeline change les données. Le générateur lit les données de René (en lecture seule), appelle le modèle et tient un brouillon : il n'écrit aucun fichier de jeu.

### Importer un fichier

"Import a file…" ouvre "Import a question set" : "A set file's YAML becomes a draft with its own id: no set is overwritten, nothing is written until « Save set »." Le YAML est collé ("Question set YAML") ou lu depuis un fichier ("Choose a file…"), 256 Ko au plus (un compteur montre la taille). Les chiffres et citations attendus sont gardés tels que le fichier les a écrits, pas recalculés sur les données d'aujourd'hui. "Make a draft" le lit (`POST /console/question-sets/drafts/import`). Un fichier refusé montre les premières erreurs (YAML invalide, clé inconnue, deux questions de même identifiant, aucune question) ; un fichier trop gros reçoit "<fichier> is over 256 KB: not read."

### À partir d'une conversation

"From a conversation…" ouvre "A set from a conversation" : la PO colle l'identifiant d'un fil de chat de René (`chat-` suivi de 32 chiffres hexadécimaux, affiché dans l'en-tête du chat ; "A thread id reads chat- then 32 hex digits."). "Code reads the thread: no model is called, nothing is written." Les messages du fil, dans l'ordre, deviennent les questions ; les réponses de René sont gardées comme une session enregistrée, jamais reposée. Une nouvelle session en mode conversation rejoue les messages dans une seule conversation. Le code n'attend rien de ces questions : ce sont les notes de la PO qui les jugent. "Make a draft" le lit (`POST /console/question-sets/drafts/conversation`) ; un refus donne la raison (fil inconnu, fil encore en cours, aucun message).

### Modifier un jeu et enregistrer un brouillon

"Edit set…" ouvre "Edit <nom>" et un brouillon ouvre "Save the draft" ("Nothing is written yet. Edit the questions and what a right answer holds, name the set, pick its folder, then « Save set »."). Le formulaire contient "Set name" (le texte indicatif est "No title: its id names it"), "Folder", et pour chaque question ses mots, "Expected figures" (`label = value`, un par ligne) et "Expected cites" (`type ids | label`, un par ligne), avec "Move up", "Move down" et "Remove" ; "New question" en ajoute une, avec un choix "follows" ("nothing: asked alone" ou un identifiant de question) et "Add question". "Change anything, then save once: the set is checked whole and written in one step." Boutons : "Save set" (un brouillon, `PUT /console/question-sets/drafts/{draft}` ; un jeu enregistré se modifie avec `PUT /console/question-sets/sets/{set}`) et "Discard draft". Une question sans outil nommé est notée sur ses seuls chiffres et citations. Un jeu tiré d'une conversation garde ses questions : on peut seulement le renommer ou le déplacer.

### La fiche de test

La fiche de test apparaît dans chaque question du Bench : les lignes "tests", "tools", "about" et "asked" décrites dans « Les faits attendus d'une question ». Elle est écrite par le code et jamais par un modèle.

Source: `web/components/bench/words/sets.ts`, `web/components/bench/sets/`, `web/app/console/bench/rene/sets/`, `web/app/console/bench/rene/test-card.tsx`, `api/app/bench/routes/sets.py`, `api/app/bench/targets/rene/subjects.py`, `evals/assistant/golden/README.md`
