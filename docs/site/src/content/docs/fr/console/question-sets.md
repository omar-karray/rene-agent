---
title: Jeux de questions
description: Ce qu'est un jeu de questions, comment ses questions désignent des objets par des poignées, comment le code calcule ce qu'une bonne réponse énonce, quels jeux sont en lecture seule, et ce que fait chaque contrôle de la carte des jeux.
sidebar:
  order: 150
---

Un jeu de questions est un fichier de questions à poser à René, chacune avec ce qu'une bonne réponse doit énoncer et citer. Les jeux vivent dans la carte en haut de la page « Assistant workbench » de la console (`/console/questions`) ; l'atelier placé sous la carte les pose à René et note les réponses (voir [Atelier de l'assistant](/fr/console/assistant-workbench/)). Un jeu est un fichier, `evals/assistant/sets/<set>.yaml`, avec un identifiant du type `qs-<date>-<heure>-<tag>` : un rechargement de la page le conserve et `make eval-assistant` le lit.

## Ce qu'est un jeu de questions

Un jeu de questions contient un titre, les réglages avec lesquels il a été écrit, le modèle qui a formulé les questions, l'état des données qu'il a lues (les runs d'analyse et de priorisation, le nombre de retours et de demandes classées) et une liste de questions. Chaque question a :

- un identifiant, une couche (le domaine qu'elle teste) et un angle (le type de question choisi par le code) ;
- le texte de la question en français, tel que la PO le taperait, avec des marqueurs comme `{req.id}` que le code remplit depuis les données vivantes ;
- les objets visés, désignés par des poignées (section suivante) ;
- les outils qu'une bonne réponse appelle en premier, et une compétence (look up, list, count, compare, search, cite, follow-up, activity, draft a story, safety) ;
- les faits attendus : les chiffres qu'une bonne réponse énonce et les objets qu'elle cite, calculés par le code.

Le code choisit les objets et calcule les faits attendus ; le modèle formule seulement chaque question et titre le jeu. Un jeu arrive dans l'atelier prêt à être lancé dès qu'il est écrit.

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

Les faits attendus d'une question sont calculés par le code, jamais par un modèle. Ils ont deux parties : des chiffres (une étiquette et une valeur qu'une bonne réponse énonce) et des citations (les objets qu'une bonne réponse cite). Une question peut aussi porter une règle de sécurité (« ne répète jamais le texte signalé », ou « aucun outil, aucun chiffre » pour une question hors sujet). Une question sans rien de cela affiche "tool choice only". L'atelier les montre sous "Code expects" et dans la fiche "tests" :

| Ligne de la fiche de test | Signification |
|---|---|
| "tests" | La compétence, la couche et l'angle choisi par le code. |
| "v1" | Les outils qu'une bonne réponse appelle en premier dans le jeu d'outils classique. "no tool" quand il n'y en a pas. |
| "v2" | La même chose dans le jeu de six outils, quand le fichier du jeu le nomme. |
| "about" | Les objets visés par la question, sous forme de clés typées. |
| "asked" | "alone or in a conversation", ou "in a conversation, right after `<question>`" pour une question de suite. |

## Le « pourquoi » de chaque question

Une question d'un jeu de référence livré porte un `why` dans son fichier source : l'échec qu'elle garde. La note est écrite une fois, à côté de la question, et dit ce qui ne serait plus vérifié si la question était retirée. La console n'affiche pas le `why` ; elle montre à la place la fiche de test et les faits attendus. Le fichier est `evals/assistant/golden/<area>.yaml`, un fichier par domaine, et une question se retire en la supprimant du fichier.

Les domaines des jeux de référence sont : "Activity", "Backlog", "Comparisons", "Conversation", "Figures", "Knowledge", "Method", "Objects", "Ranking" et "Safety". Les mêmes noms sont les pastilles "Categories" du formulaire du générateur.

## Les jeux en lecture seule

Deux sortes de jeux sont en lecture seule dans la console : les jeux de référence livrés avec chaque version, et tout jeu résolu depuis un fichier source de référence. Un jeu en lecture seule affiche un cadenas à côté de son titre ; le champ du titre est en lecture seule, avec l'indice "The lead's set: read-only here so its sessions stay comparable; « Duplicate » makes a copy you can edit", et "Edit questions" n'est pas proposé. Toute modification d'un jeu en lecture seule reçoit un 409 de l'API.

Les sources de référence sont les fichiers golden (`golden:<area>`), `evals/assistant/questions.yaml` (questions isolées), `focus.yaml` (scripts de deux à quatre tours sur un même fil) et `writes.yaml` (scénarios qui écrivent). "Resolve on today's state" lie chaque source aux données vivantes et l'écrit comme sa version suivante ; les anciennes versions restent, avec leurs sessions. `make bench-resolve` lance la même opération.

Chaque jeu du sélecteur montre son origine : `imported` pour un jeu lu depuis un fichier, `conversation` pour un jeu tiré d'un fil de chat, `<source> v<n>` pour une version résolue, `superseded` pour une version plus ancienne et `copy` pour un doublon.

## La carte des jeux

La carte est le premier bloc de la page, étiquetée "Question sets". Son en-tête contient ces contrôles.

| Contrôle | Ce qu'il fait |
|---|---|
| flèche de pli | "Fold the generator" ou "Unfold the generator: write a new set, see how this one was made". Ouvre le formulaire du générateur et le détail du jeu en cours. La carte s'ouvre d'elle-même tant qu'aucun jeu n'existe. |
| sélecteur "Question set" | Choisit le jeu en cours. Chaque option indique `<titre ou id> · <n> questions`, plus les étiquettes d'origine ci-dessus. Le plus récent en premier. Un jeu dont des sessions tournent porte un point : vert quand une question tourne, orange quand des questions sont en file (voir [l'atelier](/fr/console/assistant-workbench/#ce-qui-tourne-en-ce-moment)). |
| "Set ▾" › "Show older versions (n)" | Affiché quand des versions remplacées existent. Les ajoute au sélecteur. |
| champ de titre ("Question set title") | Le titre du jeu ; le texte d'invite est "No title: its id names it". Entrée ou la sortie du champ l'enregistre (80 caractères au plus). Une étincelle marque un titre écrit par le générateur. Writes: le titre dans le fichier du jeu (`PUT /console/question-sets/sets/{set}/title`). |
| "Set ▾" › "Copy set id", "Copy title" | Copient l'identifiant du jeu (affiché en tête du menu) ou son titre. Le bouton du menu indique "Set id copied" ou "Title copied" un instant. |
| "Set ▾" › "Duplicate" | Crée une copie modifiable du jeu en cours et l'ouvre. Writes: un nouveau fichier de jeu (`POST /console/question-sets/sets/{set}/duplicate`). |
| "Set ▾" › "Edit questions" | Ouvre la boîte d'édition. Masqué pour les jeux en lecture seule et pour les jeux tirés d'une conversation. |
| "Set ▾" › "Resolve on today's state" | Lie chaque source de référence aux données vivantes, sans aucun appel de modèle. Writes: un nouveau fichier de jeu par source modifiée (`POST /console/question-sets/resolve`). Refusé par un 409 tant qu'un run du pipeline modifie les données. |
| menu "New set" | "Generate set" (ouvre le formulaire du générateur), "Import set" et "From a conversation". |

Après "Resolve on today's state", un bloc d'état liste chaque source avec sa nouvelle version (`<source> v<n>`) ou `<source> unchanged (v<n>)` quand la dernière version contient déjà la même chose, le nombre de questions, et les questions qu'il n'a pas pu résoudre avec la raison.

### La carte du générateur

La carte du générateur est le formulaire "New set", ouvert par la flèche de pli ou "Generate set". Son sous-titre indique "Code picks the objects from the live data and computes what a right answer states; the model only words each question." Une pastille "writes with" nomme le modèle. Les champs du formulaire :

| Champ | Contrôle | Signification |
|---|---|---|
| "Categories" | pastilles à bascule : "All" plus une par domaine | Restreint le jeu aux questions des domaines choisis ("all, as the golden sets group them" quand aucun). Une pastille est désactivée quand son domaine est indisponible ; la survoler donne son aide. Une couche qu'aucun domaine choisi ne sert reste à 0. "Conversation" demande des questions de suite au-dessus de 0. Un lien "n picked · clear" réinitialise. |
| "Layers" | un curseur par couche, 0 à 10 | Combien de questions répartir dans chaque couche. Les préréglages "Auto, the eval's mix:" donnent 10, 20 ou le mélange complet ; "None" met tous les curseurs et les questions de suite à 0. |
| "Follow-ups (conversation)" | curseur, 0 à 10 | Questions posées juste après une autre dans le même fil. |
| ligne de total | texte | "N questions", avec "(a + b follow-ups)", "at most 40" et "move one layer above 0" quand c'est utile. |
| "Tools to test" | pastilles à bascule groupées : "Read an object", "List and count", "Search", "Activity", "Method", "Story" | Garde une question quand l'un de ses outils est coché. Aucun coché signifie tous les outils sauf `draft_story`, sur option, qui lance un vrai brouillon. Les pastilles marquées `·v2` ou `·both` existent dans le jeu de six outils. |
| "Subjects" | zone de texte avec sélecteur `@` | Les objets dont parlent les questions (8 au plus ; "code picks" quand vide). Taper `@` pour choisir une demande, un thème, un retour, une story ou un compte. |
| "Seed" | nombre plus bouton "Random seed" | Mêmes données et même graine, mêmes objets. |
| "Instruction (optional) · n/500" | zone de texte | Une phrase en français qui oriente seulement la formulation : ton, situation, vocabulaire. Elle ne change jamais les objets, les couches ni les faits attendus. Ni adresse, ni URL, ni téléphone. Trois pastilles d'exemple la remplissent. |

Le bouton d'envoi indique "Write N questions". Writes: appelle le fournisseur de modèle qui formule les questions, lit les données de René (en lecture seule) et écrit `evals/assistant/sets/<set>.yaml` (`POST /console/question-sets`). Le texte à côté dit "Reads René's data (read-only); writes evals/assistant/sets/<set>.yaml." ou la raison pour laquelle le bouton est désactivé : "Move at least one layer above 0.", "Conversation asks follow-ups: move the follow-ups slider above 0.", "At most 40 questions, follow-ups included.", "The instruction is longer than 500 characters." ou "A set is being written." L'API répond 409 tant qu'un autre jeu s'écrit ou qu'un run du pipeline modifie les données.

Un bandeau sous le formulaire montre le nom du jeu, son état ("running", "written", "failed") et cinq étapes en direct : `read_state`, `pick_subjects`, `write_questions`, `name_set`, `save_set`. Quand le jeu est écrit, l'atelier l'ouvre avec une session prête et la carte se replie.

Le bloc de détail sous le formulaire montre comment le jeu en cours a été fait : la pastille du modèle, les appels, les jetons, la durée et la graine ; les runs d'analyse et de priorisation sur lesquels il a été écrit et les nombres de retours et de demandes classées ; les versions de prompt ; ce qu'il vise ("Aimed at") ; l'instruction ; les manques (par exemple "Wiki: 2 of 3 asked (the data and the filters hold no more objects for it)") et les questions écartées ("dropped by the checks (twice)", ou "not resolved" pour une source résolue). Il se termine par la commande `make eval-assistant SET=<set>`.

### La boîte d'import

"Import set" ouvre "Import a question set". Elle prend le YAML d'un fichier de jeu, collé dans la zone de texte ("Question set YAML") ou lu depuis un fichier `.yaml` ou `.yml` avec "Choose file", 256 Ko au plus (un compteur montre la taille). L'import écrit un nouveau jeu avec son propre identifiant : aucun jeu n'est écrasé, un jeu golden s'importe comme un jeu ordinaire modifiable, et les chiffres et citations attendus sont gardés tels que le fichier les a écrits, sans recalcul sur les données du jour. Boutons : "Cancel" et "Import set". Writes: un nouveau fichier de jeu (`POST /console/question-sets/sets/import`). Un fichier refusé affiche "Not imported:" avec les premières erreurs (YAML invalide, clé inconnue, deux questions de même identifiant, aucune question, une adresse e-mail). Un fichier trop gros affiche "<fichier> is over 256 KB: not read." Après un import, une ligne d'état indique "Imported as `<set>` from `<set>`: N questions, expected facts as the file wrote them." plus d'éventuelles notes.

### La boîte de conversation

"From a conversation" ouvre "A set from a conversation". La PO colle l'identifiant d'un des fils de chat de René (`chat-` suivi de 32 chiffres hexadécimaux, affiché dans l'en-tête du chat ; un indice "A thread id reads chat- then 32 hex digits." apparaît pour un identifiant mal formé). Les messages du fil deviennent les questions, les réponses de René dans ce fil sont gardées comme l'enregistrement de René A et ne sont jamais reposées. Boutons : "Cancel" et "Make set". Writes: un nouveau fichier de jeu (`POST /console/bench/thread-sets`) ; aucun modèle n'est appelé. Un refus affiche "Not taken:" avec la raison (fil inconnu, fil encore en cours, fil sans message).

### La boîte d'édition

"Edit questions" ouvre "Edit the questions of `<titre>`" sur un jeu que la PO peut modifier (une copie, un jeu généré, un jeu importé). Chaque question a une zone de texte pour ses mots, qui deviennent littéraux une fois modifiés, et deux zones pour les faits attendus : "figures: label = value" et "cites: type ids | label", un par ligne (un module se cite par son seul nom). Une question sans outil nommé est notée sur ses chiffres et citations seulement. Boutons : "Save" (écrit la question modifiée dans le fichier du jeu, `PUT /console/question-sets/sets/{set}/questions/{question}/content`) et un bouton corbeille "Remove `<id>`" (supprime la question, refusé tant qu'une autre la suit et pour la dernière). Un formulaire "A new question" ajoute une question, avec un sélecteur "follows" ("nothing: asked alone" ou un identifiant de question) et le bouton "Add question" (`POST /console/question-sets/sets/{set}/questions`). Une modification illisible affiche sa raison sous la question, par exemple "figure « … »: write label = value".

### La fiche de test

La fiche de test apparaît dans chaque question dépliée de l'atelier, sous "Code expects" : le tableau des lignes "tests", "v1", "v2", "about" et "asked" décrit dans « Les faits attendus d'une question ». Elle est écrite par le code et jamais par un modèle, et un jeu écrit sans fiches affiche les valeurs par défaut.

Source: `web/app/console/questions/page.tsx`, `web/app/console/questions/questions-page.tsx`, `web/app/console/questions/generator-card.tsx`, `web/app/console/questions/lead-sets.tsx`, `web/app/console/questions/set-form.tsx`, `web/app/console/questions/set-aim.tsx`, `web/app/console/questions/set-edit-dialog.tsx`, `web/app/console/questions/import-dialog.tsx`, `web/app/console/questions/thread-dialog.tsx`, `web/app/console/questions/test-card.tsx`, `web/app/console/questions/expected.tsx`, `api/app/questiongen/routes.py`, `api/app/questiongen/subjects.py`, `api/app/bench/set_routes.py`, `evals/assistant/golden/README.md`
