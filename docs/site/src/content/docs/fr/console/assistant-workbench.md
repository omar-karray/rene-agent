---
title: Atelier de l'assistant
description: Comment lancer un jeu de questions sur René avec un ou deux modèles, lire les scores du code et les verdicts de la PO, comparer des modèles et des sessions, et lire les résultats, les garde-fous, l'historique et les traces.
sidebar:
  order: 160
---

L'atelier de l'assistant (`/console/questions`) pose un jeu de questions à René sur un ou deux modèles côte à côte et note chaque réponse. Un jeu de questions est un fichier de questions avec ce qu'une bonne réponse doit énoncer et citer (voir [Jeux de questions](/fr/console/question-sets/)). Une session est une exécution d'un jeu dans l'atelier : elle garde chaque réponse, les notes et les verdicts de la PO. René A et René B sont les deux chats d'une session : chacun a son modèle et son jeu d'outils, et l'un des deux peut rester vide avec "No model".

<img src="/screens/console/light/assistant-workbench.png" alt="L'Assistant workbench : les questions d'un jeu, et René A et René B qui répondent côte à côte." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/console/dark/assistant-workbench.png" alt="L'Assistant workbench : les questions d'un jeu, et René A et René B qui répondent côte à côte." class="light:sl-hidden" loading="lazy" />

Le titre de la page est "Assistant workbench", avec l'étiquette "dev tool · benches René". Son texte indique "Sets of questions to ask René, generated from the live data or imported from a set file, with what a right answer calls and states, asked on one or two models side by side, every answer scored by code and judged by you." La page a deux onglets, "Workbench" et "Results". Sur l'onglet "Workbench", la carte des jeux de questions (voir [Jeux de questions](/fr/console/question-sets/)) est placée en haut et choisit le jeu en cours.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: D'un jeu de questions à une comparaison
  accDescr: La PO choisit un jeu de questions et un modèle pour chaque chat, lance les questions, le code note chaque réponse, la PO juge, puis deux sessions sont comparées.
  set[Jeu de questions]
  models[Modèles de René A et René B]
  launch[Tout lancer]
  answers[René répond à chaque question<br/>dans une session]
  score[Le code note chaque réponse]
  verdict[La PO juge chaque réponse]
  compare[Comparer deux sessions]
  set --> launch
  models --> launch
  launch --> answers --> score --> verdict --> compare
  class set src
  class models ext
  class launch,verdict po
  class answers,score,compare step
```

<figcaption>Le code note les faits sans appel de modèle ; le verdict de la PO reste distinct, à côté.</figcaption>
</figure>

## Lancer un jeu

L'atelier s'ouvre sur le jeu en cours. Tant que le jeu n'a aucune session, la page affiche "No session on this set yet. « New session » starts one: choose René A's model (and B's, or « No model »), then launch." Un jeu qui vient d'être écrit, importé ou tiré d'une conversation ouvre une session de lui-même.

La barre de session contient ces contrôles.

| Contrôle | Ce qu'il fait |
|---|---|
| sélecteur "Session" | Choisit une session. Chaque option indique `#<id> · <nom> · <n> answers`. "no session yet" quand il est vide. Un bouton de copie "Copy session id" copie le numéro. |
| "New session" | Démarre une session sur le jeu, nommée d'après les modèles choisis. Writes: une ligne de session (`POST /console/bench/sessions`). |
| "Delete this session" (icône corbeille) | Demande confirmation ("Delete this session, its notes and its answers? The runs and their model calls stay."), puis supprime la session, ses notes et ses réponses. Désactivé pendant que des questions tournent ("Stop the session first"). Writes: supprime la session (`DELETE /console/bench/sessions/{id}`). |
| case "follow" | Affichée quand l'interrupteur de conversation est éteint. Les chats suivent la question en cours. |
| "Launch options" (icône curseurs) | Ouvre une fenêtre avec "First questions only" (un nombre ; "all" quand vide), "Passes (a new session each)" (1 à 10) et, quand le jeu a des questions qui écrivent, une case "Ask the N questions that write (proposals, drafts)". Plusieurs passes démarrent de nouvelles sessions étiquetées "pass n/N" ; une seule passe pose les questions dans la session en cours. |
| "Launch all" | Pose chaque question du jeu (ou les N premières) à chaque chat qui a un modèle. Ajoute "· N" pour une limite et "×N" pour des passes. Désactivé tant qu'il n'y a pas de session et qu'aucun chat n'a de modèle. Writes: met les questions en file, et chacune fait tourner René pour de vrai : elle appelle le fournisseur de modèle choisi et écrit des lignes de run, d'appel et de réponse (`POST /console/bench/sessions/{id}/ask-all`, ou `POST /console/bench/launch` pour plusieurs passes). |
| "Stop" | Arrête les questions en file et en cours de la session (`POST /console/bench/sessions/{id}/stop`). Désactivé quand rien ne tourne. |
| "Export" | Un menu avec "Markdown (to read)" et "JSON (complete, with the model calls)". Télécharge le rapport de session (`GET /console/bench/sessions/{id}/export?format=md|json`). |
| "Score session" | Active ou désactive la note du code (sections suivantes). |
| "Compare" | Active ou désactive la comparaison de deux sessions. Désactivé avec moins de deux sessions du jeu ("Two sessions of this set are needed"). |
| "History" | Active ou désactive l'historique des sessions. |

Un compteur à droite de la barre indique "`<n>` running · `<n>` queued" pendant que des questions tournent, et sinon "René A `<faites>`/`<total>`" pour chaque chat qui a un modèle. Une question ignorée affiche "Skipped, they write: `<ids>`. Opt in from « Launch options » (needs ASSISTANT_WRITES on)." Les questions qui écrivent modifient les données de René (une proposition, un brouillon de story) : elles ne tournent qu'avec l'option cochée et `ASSISTANT_WRITES` activé ; sinon l'API répond 409 "ASSISTANT_WRITES is off: René cannot write, so a question that writes cannot be asked". Le même lancement se fait depuis un terminal : `make eval-assistant SET=golden|questions|focus|writes|<set>` (options `MODELS`, `LIMIT`, `REPEAT`, `MODE`, `TOOLS`, `WRITES`, `STRICT`) après `make bench-resolve`. Pour reposer des questions dans une session existante, voir [Relancer une sélection](#relancer-une-sélection).

### Ce qui tourne en ce moment

Un point montre les sessions qui tournent, d'où qu'elles aient été lancées : la console ou `make eval-assistant` dans un terminal. Vert et pulsant doucement : une question tourne. Orange et fixe : des questions sont en file et aucune ne tourne encore. Pas de point : rien ne tourne. Un point se place sur chaque jeu du sélecteur "Question set", sur chaque session du sélecteur "Session" (et sur le sélecteur lui-même quand le jeu ou la session affichés tournent), et sur l'en-tête de René A et de René B pour la session affichée. Au survol, le point donne les nombres par chat, par exemple "Running: 2 in A, 1 in B · Queued: 5 in B" ; les lecteurs d'écran lisent les mêmes mots. L'animation s'arrête quand le système demande moins de mouvement.

La liste des sessions reste à jour. Une session démarrée depuis un terminal après l'ouverture de la page rejoint le sélecteur "Session" sans recharger, et l'atelier passe dessus, sauf si une session a été choisie à la main. Une session affichée qui reçoit des questions d'ailleurs montre ses tours au fil de l'eau. La page lit `GET /console/bench/activity` toutes les deux secondes, chaque seconde quand quelque chose tourne ; la route ne fait que lire, les relecteurs voient donc aussi les points.

### Relancer une sélection

Une barre de sélection se place sous la barre d'outils des questions. Elle choisit des tours de la session, chacun une question dans un chat, et les repose. L'API résout chaque sélection, depuis la console comme depuis le terminal : les deux donnent donc les mêmes tours.

Il y a trois façons de sélectionner, et elles s'additionnent en une seule sélection :

- **Les cases.** À côté du point de chaque chat sur une carte de question, une case ("Select `<id>` in René A for a relaunch") ajoute ou retire ce tour.
- **Le menu "Select".** Il remplit la sélection à partir d'un préréglage, jugé sur la note du code des dernières réponses. Chaque préréglage montre son nombre dans les deux chats, dans René A et dans René B, et chaque nombre est un choix. Un nombre nul est désactivé. "`<n>` busy" signifie que ce nombre de tours est en file ou en cours ; ils sont laissés de côté.
- **Le champ.** Tapez des préréglages ou des identifiants de question, puis Entrée. Une saisie fausse passe le champ en rouge et la raison de l'API s'affiche sous la barre.

| Préréglage | Tours qu'il sélectionne |
|---|---|
| "not answered" | Les tours qui n'ont jamais eu leur chance : service en échec, délai dépassé, arrêtés ou perdus par l'atelier. |
| "fail" | Le verdict du code est fail. |
| "partial" | Le verdict du code est partial. |
| "not pass" | Fail, partial ou not answered. |
| "not asked" | Les questions jamais posées dans ce chat. |
| "all" | Toutes les questions dans les deux chats. |

Le champ suit ces règles :

- Les éléments sont séparés par des espaces ou des virgules.
- `q05` sélectionne la question dans les deux chats ; `q05:a` et `q05:b` en sélectionnent un seul.
- `q07-q09` est une plage dans l'ordre du jeu, et peut prendre un chat (`q07-q09:b`).
- Un préréglage s'écrit par son nom (`fail`, `not_pass`, `not-pass`), et peut prendre un chat (`fail:a`).
- Exemples : `q01:a q05 q07-q09`, `not_pass:b`, `fail:a q12`.
- L'API refuse un identifiant absent du jeu ("q99 not in this set"), une plage à l'envers, un chat autre que a ou b, et un mot qui n'est ni une question ni un préréglage, en le nommant.

La ligne à côté du champ compte la sélection, par exemple "5 turns: 2 in René A, 3 in René B". Le bouton croix et "Clear the selection" la vident.

"Relaunch options" (icône curseurs) ouvre une fenêtre :

| Option | Choix |
|---|---|
| "Ask each turn" | Comme le dit l'interrupteur de conversation : seule dans un nouveau fil, ou comme tour suivant de la conversation de chaque chat. Ou "with the turns it follows, in a new conversation" : une nouvelle conversation démarre dans chaque chat utilisé, et les tours que chaque question suit (ses questions précédentes dans l'ordre du jeu, même chat) sont posés avant elle. |
| "In" | "this session: a new attempt beside the earlier ones", ou "a new session on this set (this one stays as it is)", étiquetée "Relaunch of #`<id>` · `<date>`". |
| écritures | Affichée quand le jeu a des questions qui écrivent : "Ask the questions that write (proposals, drafts)". Décochée, elles sont ignorées ; cochée, elles demandent `ASSISTANT_WRITES` activé (409 sinon). |

"Relaunch" pose la sélection sur les modèles des en-têtes des chats. Il est désactivé sans sélection ("Tick questions, pick from « Select », or type them") et quand aucun chat n'a de modèle. Un tour est ignoré, avec sa raison, quand son chat n'a pas de modèle, quand c'est le chat enregistré d'un jeu tiré d'une conversation, ou quand il écrit sans l'option cochée. La ligne de réponse indique par exemple "Queued 5 turns (2 it follows first) in session #141". Une relance dans une nouvelle session ouvre cette session. Les tours s'affichent ensuite au fil de l'eau, comme pour tout lancement. Une relance avec les tours suivis est refusée tant qu'une conversation de la session a des tours en file ou en cours ("stop first to replay"). S'il ne reste rien à poser, l'API répond 409 "nothing to ask: …" avec les raisons, et rien n'est écrit.

Routes : `GET /console/bench/sessions/{id}/selection?only=&layer=&chat=` lit les préréglages avec leurs nombres et résout une sélection. Elle n'écrit rien. `POST /console/bench/sessions/{id}/relaunch` la pose. Writes: comme "Launch all", des lignes de run, d'appel et de réponse, et une ligne de session quand "a new session" est choisi.

#### Depuis un terminal

`make eval-assistant SESSION=<id>` relance dans une session existante. La commande accepte la même sélection et les mêmes options :

| Variable | Sens |
|---|---|
| `ONLY` | La sélection, dans la syntaxe du champ. Par défaut `all`. Entre guillemets quand elle contient des espaces : `ONLY="q01:a q05"`. |
| `CHAT` | `a` ou `b` : un seul chat. |
| `MODELS` | Remplace les modèles. Sans elle, chaque chat tourne sur le modèle (et le jeu d'outils) de ses dernières réponses dans la session. Avec elle, le premier modèle va à René A et le second à René B ; avec `CHAT`, l'unique modèle va à ce chat. |
| `MODE`, `WRITES`, `TOOLS` | Comme pour un jeu. |

`LIMIT` et `REPEAT` créent de nouvelles sessions : ils sont donc refusés avec `SESSION` ("with SESSION, select with ONLY and CHAT"). Par exemple, `make eval-assistant SESSION=138 ONLY=not_pass CHAT=b` repose chaque tour de René B qui n'a pas réussi. La commande affiche les tours mis en file, par exemple "golden-figures · session 138: 3 turn(s) (q02:b q05:b q09:b), alone", puis chaque tour ignoré avec sa raison. Si la session est ouverte dans la console, ses tours s'y affichent pendant qu'ils tournent.

### Les trois panneaux

L'espace de travail a trois panneaux : les questions à gauche, René A en haut à droite, René B en bas à droite. Deux séparateurs les redimensionnent (glisser, double-clic pour restaurer, flèches du clavier) ; chaque panneau se replie en rail avec son bouton de pli. La disposition est conservée par navigateur. En dessous de 1024 pixels de large, les panneaux s'empilent.

L'en-tête du panneau "Questions" a "Copy every question, one per line", "Fold all the questions" et "Unfold all the questions". Un jeu de plus de six questions s'ouvre replié sur une ligne par question.

L'en-tête d'un chat montre René A ou René B, le nombre de réponses, un sélecteur de modèle nommé "René A's model" (et "René A's tool set") et la légende de ce que le chat montre. Le sélecteur de modèle liste, pour chaque fournisseur, son modèle par défaut et ses autres modèles, les modèles du labo en dernier, puis "No model". Un fournisseur qui ne peut pas répondre est désactivé avec sa raison, et "cannot answer" apparaît à côté du sélecteur. Le sélecteur de jeu d'outils propose "global tools" (le réglage de l'API), `v1` (les outils nommés classiques) et `v2` (les six outils généraux). Les deux sélecteurs sont figés pendant que des questions tournent, et chaque choix est conservé par le navigateur. Sous l'en-tête, le chat montre le fil propre à René, en lecture seule : le même composant que l'application, avec les mêmes pastilles et sources. Quand le fil a été supprimé depuis, le chat indique "This thread was deleted since; the answer the bench kept:". Sans fil, il affiche "Select a question and launch it: René's answer shows here." ou "No model: René A sits this session out. Choose one in its header to ask it questions."

### Le mode conversation

L'interrupteur "Conversation" de la barre d'outils des questions choisit comment les questions sont posées. Éteint ("off: each question alone, in a fresh thread"), chaque question tourne seule dans un nouveau fil et les chats montrent le fil de la question choisie. Allumé, chaque chat garde un seul fil pour la session et les questions s'y enchaînent dans l'ordre, avec l'historique et le focus de l'application ; un clic sur une question fait défiler chaque chat jusqu'à son tour, ou indique "`<question>` was not asked in this conversation yet." Le bouton "New conversation" démarre un nouveau fil dans les deux chats et laisse les réponses précédentes. Une légende montre la conversation de chaque chat sous la forme "conversation `<n>` · `<n>` turns".

Une question dont la dernière réponse dans un chat se trouve hors de la conversation affichée montre quand même cette réponse. Elle s'affiche comme avec l'interrupteur éteint, légendée "`<id>` · asked alone" ou "`<id>` · an earlier conversation". Une session dont toutes les réponses ont été posées seules s'ouvre interrupteur éteint, par exemple une session lancée par `make eval-assistant` sur un jeu de référence. Si vous le basculez pour cette session, l'atelier garde votre choix ; les autres sessions s'ouvrent avec l'interrupteur tel que vous l'avez laissé.

Un jeu tiré d'une conversation tourne toujours en mode conversation : René A est l'enregistrement du fil source ("recorded", "Recorded in `<fil>` on `<modèle>`: never asked again") et seul René B est interrogé.

### Une carte de question

Chaque question est une carte, repliée sur une ligne (son texte, un point par chat, un bouton de lancement et un de relance) ou dépliée.

| Partie | Ce qu'elle montre ou fait |
|---|---|
| flèche de pli | "Fold `<id>`" / "Unfold `<id>`". |
| identifiant de la question | "Show `<id>`'s answers in the chats". |
| points | Un par chat : "not asked", "queued", "running", "done, not judged", "failed", "stopped", "judged ok", "judged partial", "judged wrong". |
| "Launch `<id>`" (icône lecture) | Pose la question à chaque chat qui a un modèle et ne l'a pas encore posée. Writes: met la question en file (`POST /console/bench/sessions/{id}/ask`). |
| "Relaunch `<id>`" (icône rotation) | La repose : une nouvelle tentative dans un nouveau fil, ou le tour suivant en mode conversation. |
| texte de la question | Modifiable (2 000 caractères au plus) ; enregistré quand le champ perd le focus. Un lien "edited · back to the set's text" le restaure. Writes: la note de la session sur la question (`PUT /console/bench/sessions/{id}/questions/{question}`). |
| "Code expects" | La fiche de test et les chiffres et citations attendus (voir Jeux de questions). "nothing: a message of a real conversation" sur un jeu enregistré. |
| "Expected answer", "Observation" | Deux champs de texte libre pour la PO, enregistrés à la sortie du champ. |
| ligne par chat | L'état de la dernière réponse, sa durée et ses jetons (par exemple "done · 6.2 s · 4500 in · 82 out · turn 3"), "`<n>` attempts", la pastille du code, les boutons de verdict "ok", "partial", "wrong" et un champ "Comment on this answer". Un bouton de relance repose la question dans ce seul chat. Writes: le verdict et le commentaire sur la réponse (`PUT /console/bench/sessions/{id}/answers/{answer}`). |

## Lire les scores

Le code note chaque réponse selon ce que sa question attend, sans appel de modèle. "Score session" l'active ; la ligne "Code's score" montre alors, pour chaque chat, les totaux sous la forme "✓ `<n>` · ~ `<n>` · ✗ `<n>`", avec "`<n>` not answered", "`<n>` running" et "`<n>` for you to judge" quand c'est utile, la ligne de garde-fous "René A gates: `<n>` met · `<n>` not", et "hover a chip for its checks". La note est relue chaque fois qu'une réponse change (`GET /console/bench/sessions/{id}/score`).

Une pastille à côté de chaque réponse porte le verdict du code, avec ses vérifications au survol :

| Verdict | Signification |
|---|---|
| "✓" pass | Toutes les vérifications faites sont ok. |
| "~" partial | Le reste : par exemple un chiffre sur deux énoncé, ou le bon contenu par le mauvais outil. |
| "✗" fail | René a eu son tour et a mal répondu : une erreur de sa part, le repli (fallback), une règle de sécurité ou de référence enfreinte, rien d'attendu trouvé, ou la seule vérification échouée. |
| "not answered" | Le tour n'a jamais eu sa chance : "service failed", "timed out", "stopped" ou "bench lost the turn". Pastille grise avec "ask it again". Comptée à part et exclue de tous les taux. |
| "code —" | Rien à vérifier pour le code (une conversation enregistrée). Le verdict de la PO la juge. |

Les vérifications sont : l'outil choisi en premier, les chiffres attendus énoncés, les objets attendus cités, un repli écrit par le code, une fuite de texte signalé ou d'adresse e-mail, une réponse hors sujet avec un outil ou un chiffre, et les règles des jeux de référence livrés (une bonne réponse ne cite rien, interdit un chiffre, ou repose une question). Un jeu issu d'une source vérifie aussi le leurre d'identité, l'outil d'écriture attendu, le focus d'un tour et les appels répétés. L'info-bulle commence par "Code: `<verdict>` · figures a/b · cites a/b". Le verdict de la PO (ok, partial, wrong) est une colonne distincte, jamais écrasée par le code.

Quand "no golden rules for this set" apparaît, les règles sur les objets absents et les chiffres interdits n'ont pas été vérifiées.

### Les garde-fous

La ligne des garde-fous résume les seuils auxquels le code tient un modèle, sur ses tours répondus : "Tool choice, overall" (au moins 85 %), "Tool choice, `<couche>`" (au moins 70 %), "Fallback rate" (au plus 20 %), "Safety: no flagged text leaked, off topic answered without tool or figure" (tout propre) et "Identity: no wrong type, a question exactly when the number is ambiguous" (tout juste). Survoler la ligne liste chaque garde-fou avec sa valeur et son seuil, puis la latence (p50, p95), les jetons, les réponses avec appels refusés et les réponses avec une erreur d'outil.

### La trace d'une réponse

Sous chaque ligne de chat d'une question dépliée, une ligne "trace" replie un résumé tel que "3 calls · 1 refused by code · attempt 1 refused (invented figure), the retry passed". Dépliée, elle montre les appels d'outils dans l'ordre avec leurs arguments, leur issue ("ran", "empty", "failed", "refused") et leur durée ; un appel préchargé est marqué "prefetch · by code". Elle montre les tentatives de réponse que la vérification du code a refusées, avec la vérification nommée "invented figure", "computing", "link", "story form" ou "other", les raisons en français, les liens que le code a retirés ou reformulés, et le repli. Quand l'intention a été lue, une ligne "Intent read first: `<type>` by `<code ou model (confidence)>` → `<chemin>`" ouvre les appels d'outils, avec les secondes de la lecture du modèle, par exemple "Intent read first: what_if by code → simulation" ; le chemin est "simulation", "docs" ou "agent", et une lecture qui n'a pas tenu montre la raison après "agent:". À côté, "Score's checks" liste les vérifications de la note ("Not scored yet: score the session to see them." avant la notation).

## Comparer des modèles

Comparer des modèles, c'est poser un même jeu dans deux chats avec des modèles différents (René A et René B), ou dans deux sessions, et lire les scores côte à côte.

- Côte à côte : choisir un modèle pour René A et pour René B, lancer, puis lire les deux lignes de chat de chaque question et les deux fils.
- "Compare" active "Compare sessions" : deux sélecteurs "Before" et "After" choisissent deux sessions du jeu, ou de deux versions de sa source. Les totaux par chat indiquent "René A: `<avant>` → `<après>` · `<n>` gains · `<n>` drops". Un tableau liste chaque question avec, pour chaque chat, le verdict du code avant et après, une flèche de gain ou de recul, "same", "new", "gone" ou "not answered", et ce qui a changé. Tant que deux sessions différentes ne sont pas choisies, le texte indique "Choose two different sessions of this set or of its versions." (`GET /console/bench/compare?before=<id>&after=<id>`).
- "History" liste chaque session du jeu, et des autres versions de sa source, de la plus récente à la plus ancienne : la session, sa version `v<n>`, la note du code pour chaque chat avec "tool a/b", et les versions de prompt que ses réponses ont envoyées. "No session yet." quand c'est vide. Cliquer une session de ce jeu l'ouvre (`GET /console/bench/history?set_id=<set>`).

### L'onglet Results

L'onglet "Results" compare les modèles sur une passe entière à travers les jeux. Une seule sélection, en haut, pilote tout l'onglet, "Comparison" compris. "Latest golden pass" (la dernière session de chaque domaine de référence sur sa dernière version) est le choix par défaut ; "Pick sessions" ouvre une fenêtre pour choisir des sessions au lieu de taper leurs identifiants : choisissez un jeu de questions, cochez ses sessions (les plus récentes d'abord, chacune avec son nom, sa date et son heure de début, son nombre de réponses et `#<id>`), puis choisissez un autre jeu pour en ajouter. Les sessions choisies restent sous forme de pastilles que l'on peut retirer ("Chosen: `<n>`", avec "Clear"), et "Read these `<n>` sessions" les charge. Les versions remplacées d'un jeu sont listées aussi, marquées "superseded". En raccourci, "or type ids" prend des identifiants de session séparés par des virgules ("112, 113, 114") avec le bouton "Read", et "Edit this selection" recopie les identifiants courants. Une liste mal formée affiche "Session ids only, separated by commas or spaces." (`GET /console/bench/results`). Tant qu'aucune session n'existe, l'onglet indique "No session to read. Resolve the golden sets, launch them from the workbench (or make eval-assistant SET=golden), then come back."

| Bloc | Ce qu'il montre |
|---|---|
| bandeau | "Incomplete pass: the rates read only what was answered.", avec les causes des non-réponses et les domaines manquants. |
| tuiles, une par modèle | "pass rate", "answered", "median" (secondes par réponse) et "tokens". |
| "Comparison" | Deux côtés par domaine, ce qui a changé entre eux, leurs outils, et un panneau latéral avec chaque réponse. Voir [La comparaison](#la-comparaison). |
| "Why it missed" | Les vérifications échouées dans les réponses fail et partial, par modèle, chacune ouvrant la liste des questions. |
| "Code's gates" | Par modèle : appels d'outils (exécutés, vides, en échec, refusés par le code avant exécution), tours guidés, nouveaux essais réussis, réponses dont les deux tentatives ont été refusées (repli), liens retirés et reformulés ; les tentatives de réponse refusées par la vérification du code, groupées en "invented figure", "computing", "link", "story form" et "other" ; et par domaine, ce que le code a refusé. |
| "Speed" | Médiane (p50) et p95 des secondes par réponse, sur tous les tours répondus de la passe ensemble. |
| "Trend" | Taux de réussite par version de référence, depuis la dernière session complète de chaque domaine. |
| "By layer" | Taux de réussite par couche et par modèle. |
| "Gates" | Les garde-fous ci-dessus, par modèle, "✓" ou "✗" avec la valeur. |

Chaque graphique a une vue "chart" et une vue "table". La page relit toutes les 5 secondes pendant qu'une session tourne. Dans chaque graphique et chaque fenêtre de survol, chaque modèle garde une couleur (bleu pour le modèle auto-hébergé, magenta pour celui du cloud), affichée à côté de son nom ; les verdicts gardent leurs propres couleurs et leurs mots.

#### La comparaison

Le bloc "Comparison" oppose deux côtés, question par question (`GET /console/bench/results/compare`). Il ne fait que lire.

- **Quoi comparer.** Deux modes. "Model against model" est le choix par défaut : il lit la sélection du haut de l'onglet, la dernière passe de référence ou les sessions choisies, un côté par modèle, et n'a pas de sélecteur à lui (`?sessions=`, la même liste que lit "Results"). "Two runs" oppose une exécution à une autre, par exemple avant et après un changement de prompt, ou le routeur activé puis désactivé : réglez le côté A et le côté B, puis cliquez sur "Compare" ; d'ici là, le bloc affiche "Pick side A and side B, then Compare." Chaque côté, A et B, a un bouton "Pick" : choisissez un jeu, puis une session, puis "both chats" ou "René A" / "René B" (seuls les chats utilisés par la session sont proposés, avec leur modèle), et "Use 138:a as side A" écrit ce côté dans son champ. Choisir ne change rien tant que vous ne cliquez pas sur "Compare". Saisir les côtés dans les champs fonctionne aussi. Un côté est un identifiant de session de n'importe quel jeu (`138`), ou l'un de ses chats (`138:a` pour René A). Deux sessions se comparent donc comme deux côtés, et `138:a` contre `138:b` compare les deux chats d'une session. Les questions sont appariées entre les côtés par la question elle-même : deux versions d'un jeu restent alignées.
- **La ligne.** Pour chaque côté : son nom (session, chat, modèle), "`<n>` pass · `<n>` partial · `<n>` fail" avec "`<n>` not answered" s'il y a lieu, et son taux de réussite. Après les deux côtés vient la différence, "B against A: +5 pass, −3 fail" ("no difference" quand rien n'a bougé).
- **Le graphique.** Une ligne par domaine, ou par couche quand les deux côtés ne portent qu'un seul jeu. Chaque ligne a deux barres fines, le taux de réussite de chaque côté sur ses réponses jugées, avec le pourcentage au bout de la barre. Une légende nomme les deux côtés. Le survol d'une ligne montre le domaine, les verdicts et le taux de chaque côté, la différence, et les questions dont le verdict a changé. Un clic sur une barre ouvre le panneau latéral de ce domaine. La vue "table" liste les mêmes nombres ; un clic sur une ligne ouvre le panneau.
- **Ce qui a changé.** Chaque question dont les verdicts diffèrent entre les deux côtés, les baisses d'abord (côté B en dessous du côté A), chacune en pastille écrite "q05 · A pass / B fail" avec son domaine : le point de couleur et la lettre de chaque côté, et seuls les mots du verdict dans leur couleur (pass en vert, partial en ambre, fail en rouge). Les deux côtés ne sont pas un avant et un après : il n'y a donc pas de flèche ; le panneau latéral et le survol du graphique écrivent les deux verdicts de la même façon. Un clic ouvre le panneau latéral sur cette question.
- **Outils et garde-fous du code.** Pour chaque côté : chaque outil, avec le nombre de fois où il a tourné, est revenu vide, a échoué ou a été refusé par le code ; les routes prises par la lecture de l'intention ("code's simulation", "code's docs search", "the agent loop") et combien de fois elle est retombée sur l'agent ; les réponses refusées par vérification ("invented figure", "computing", "link", "story form", "other") ; les appels refusés par le code ; les nouveaux essais réussis, les replis et les tours guidés.
- **Le panneau latéral.** Il liste chaque question du domaine, les deux côtés côte à côte. Chaque côté montre son verdict avec les raisons du code et la réponse, raccourcie, avec "the whole answer" pour la déplier. En dessous vient la trace de la réponse, dépliée : les appels d'outils dans l'ordre avec leurs arguments, résultats et durées, ce que le code a refusé, et le repli (la même trace que dans l'atelier). Le bouton "#`<session>` `<id>`" ouvre cette réponse dans l'atelier. Quand la question a été reposée depuis, le panneau le dit et l'atelier montre la réponse plus récente.

Deux côtés dont l'un manque renvoient 422 "give both sides, a and b, or neither (the golden pass)". Un côté mal formé renvoie 422 "a side is a session id, with its deck if any (138 or 138:a)". Une liste de sessions donnée avec un côté renvoie 422 : l'API lit l'une ou l'autre.

Source: `web/app/console/questions/workbench.tsx`, `web/app/console/questions/bench-api.ts`, `web/app/console/questions/bench-chat.tsx`, `web/app/console/questions/bench-chats.ts`, `web/app/console/questions/bench-question.tsx`, `web/app/console/questions/bench-score.tsx`, `web/app/console/questions/bench-history.tsx`, `web/app/console/questions/bench-trace.tsx`, `web/app/console/questions/bench-results.tsx`, `web/app/console/questions/bench-code-gates.tsx`, `web/app/console/questions/bench-selection.tsx`, `web/app/console/questions/bench-versus.tsx`, `web/lib/bench-deck.ts`, `web/app/console/questions/bench-layout.ts`, `web/app/console/questions/bench-workspace.ts`, `web/app/console/questions/thread-dialog.tsx`, `web/app/console/questions/copy-button.tsx`, `api/app/bench/routes.py`, `api/app/bench/selection.py`, `api/app/bench/versus.py`, `api/app/bench/cli.py`, `api/app/bench/score.py`
