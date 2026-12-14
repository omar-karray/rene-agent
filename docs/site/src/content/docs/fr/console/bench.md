---
title: Banc d'essai
description: Comment poser un jeu de questions à René sur un modèle par session dans le Bench de la console, lire le verdict du code, noter chaque réponse de 1 à 5, relancer ce qui a échoué, puis lire et comparer les résultats.
sidebar:
  order: 160
---

Le Bench (`/console/bench`, "Playground" › "Bench" dans le menu de la console) pose un jeu de questions à René et note chaque réponse. Un jeu de questions est un fichier de questions avec ce qu'une bonne réponse doit énoncer et citer (voir [Jeux de questions](/fr/console/question-sets/)). Le Bench a deux onglets, "Workbench" et "Results".

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: D'un jeu de questions à une comparaison
  accDescr: La PO charge un jeu de questions et crée une session sur un modèle. Le lancement pose les questions, le code donne un verdict à chaque réponse, la PO note chaque réponse de 1 à 5, et Results lit et compare les sessions.
  set[Jeu de questions]
  session[Nouvelle session<br/>un modèle]
  launch[Launch all]
  answers[René répond<br/>à chaque question]
  verdict[Verdict du code<br/>pass, partial, fail]
  grade[Note de la PO<br/>1 à 5]
  results[Résultats et<br/>comparaison]
  set --> session --> launch --> answers --> verdict --> grade --> results
  class set src
  class session,launch po
  class answers,verdict,results step
  class grade po
```

<figcaption>Le verdict du code et la note de la PO restent séparés, côte à côte ; Results compte les deux.</figcaption>
</figure>

## Sessions : un modèle chacune

Une session est un passage d'un jeu de questions sur un modèle. Le modèle est choisi à la création de la session et ne change jamais : un autre modèle est une autre session. Une session garde ses réponses, ses notes et ses remarques. Elle s'affiche dans un seul chat à la fois.

L'onglet "Workbench" contient, de haut en bas : la carte des jeux de questions (voir [Jeux de questions](/fr/console/question-sets/)), la carte "Sessions", les questions à gauche et jusqu'à quatre chats à droite. Tant que le jeu chargé n'a pas de session, la page dit "No session on this set yet. « New session » starts one: choose its model, then launch."

### Nouvelle session

"New session" ouvre une boîte "New session" avec ces champs.

| Champ | Signification |
|---|---|
| "Model" | Un modèle parmi ceux que le bench propose, écrit `<fournisseur> · <modèle>`, le modèle par défaut marqué "(default)". Un modèle qui ne peut pas répondre maintenant affiche "— cannot answer: <raison>". Jamais changé ensuite. |
| "Mode" | "alone" (chaque question dans un fil neuf) ou "conversation" (les questions dans l'ordre, comme tours d'un seul fil). Une conversation enregistrée se rejoue en mode conversation seulement. |
| "Opens in" | Le chat qui montre la session, "Chat A" à "Chat D". Il remplace la session que ce chat montrait, qui reste dans "Edit sessions". |
| "Name (optional)" | Minuscules, tirets pour les espaces, unique. Laissé vide, le bench nomme la session d'après le modèle, avec quatre chiffres hexadécimaux ("Named by the bench:"). Un nom compte 60 caractères au plus. |
| "Description (optional)" | Ce que la session teste au-delà de son modèle : un jeu d'outils, un prompt. |

Le bouton "Create session" crée la session ; elle ne pose encore rien. Écrit : une ligne de session (`POST /console/bench/sessions`). Une session peut être renommée et décrite plus tard (`PATCH /console/bench/sessions/{id}`).

### La carte "Sessions"

La carte liste les sessions montrées dans les chats, une ligne chacune : "Chat A: <nom>", le modèle, le mode ("conversation · new", "conversation · <n> turns" ou "recorded conversation"), l'avancement ("<n>/<total> answered", "nothing asked yet", "<n> running · <n> queued") et les boutons ci-dessous. "Edit sessions" et "New session" sont dans son en-tête.

| Bouton | Ce qu'il fait |
|---|---|
| "Launch all" | Pose toutes les questions du jeu (ou les N premières, voir Run options) sur le modèle de cette session. En mode conversation, c'est une conversation neuve. Écrit : met les questions en file, chacune fait tourner René pour de bon et écrit des lignes de run, d'appel et de réponse (`POST /console/bench/sessions/{id}/ask-all`). |
| "Relaunch" | Repose les questions cochées, dans cette session ou dans une nouvelle session sur le même modèle (Run options). Rien de coché : il demande de cocher des questions pour le chat. Une conversation enregistrée n'est jamais reposée. |
| "Stop" | Arrête les questions en file et en cours de la session. Désactivé quand rien ne tourne ("Nothing runs in this session"). |
| "Follow" / "Following" | Pendant que la session tourne, la question en cours est sélectionnée et le chat la montre. Choisir une autre question arrête le suivi. |
| "Retry" | Repose une question échouée. |

Une question sautée est listée ainsi : "Skipped: q05, … A question that writes needs the opt-in (options) and the target's writes on."

### Run options

Le bouton "Options" d'une ligne de session ouvre "Run options of <nom>".

| Option | Signification |
|---|---|
| "First questions only" | Un nombre : ne lancer que les N premières questions ; "all" quand vide. |
| "Passes" | Plusieurs passes créent de nouvelles sessions sur ce modèle, nommées avec -2, -3… ; une seule passe pose dans cette session. |
| "Relaunch the ticked questions" | Soit "as a launch asks (alone, or the next turn of the conversation)", soit "each with the turns it follows, in a new conversation" ; et soit "in this session: a new attempt beside the earlier ones", soit "in a new session on this model (this one stays as it is)". |
| "Ask the <n> questions that write (proposals, drafts)" | Les questions qui écrivent changent les données de René (une proposition, un brouillon de story) : elles ne tournent qu'avec cette option et tant que les écritures de la cible sont activées. Désactivée, elles sont sautées. |

## Questions et chats

La colonne "Questions" liste les questions du jeu (`q01`, `q02`…), avec pour chaque chat une petite pastille `A` à `D` qui montre l'état de ce chat : "not asked", "queued", "running", "done, not graded", "failed", "stopped", "graded 1 or 2", "graded 3" ou "graded 4 or 5". Un clic sur la pastille coche la question pour la relance de ce chat. Une question qui en suit une autre lit "A follow-up: asked right after <question>, in a conversation". ▶ pose une question ; cliquer la question montre ses réponses dans les chats. "Copy every question, one per line" copie la liste.

Jusqu'à quatre chats, "Chat A" à "Chat D", se tiennent côte à côte, chacun montrant une session. "Chat" ouvre une autre session dans le prochain chat libre ; un cinquième est refusé ("Four chats open: close one first"). Fermer un chat laisse sa session dans "Edit sessions". Un chat montre la réponse de René à chaque question, avec sa trace : les appels d'outils, les contrôles du code et les nouvelles tentatives. Le panneau d'une question ouvre le détail : les réponses, la fiche de test de la question et "Edit notes" (les mots de la question, "Expected answer" et "Observation" ; enregistrés pour toutes les sessions du jeu, et les chats posent alors les mots modifiés).

### Sélection

Le champ "Selection" coche plusieurs questions d'un coup : un préréglage ("not_answered", "fail", "partial", "not_pass", "not_asked", "all") ou des questions (`q05`, `q07-q09`), chacun éventuellement suivi de `:a` à `:d` pour un seul chat, par exemple `q01:a q05 q07-q09` ou `fail:a`. Entrée l'applique. "Select" ouvre les préréglages selon le score du code des dernières réponses, "Clear the selection" la vide. "Relaunch" dans chaque ligne de session repose alors les questions cochées.

## Verdict du code et note de la PO

Chaque réponse reçoit deux jugements séparés.

- **Le verdict du code** : "pass", "partial" ou "fail", calculé par le code à partir de ce que la question attend (les chiffres que la réponse énonce, les objets qu'elle cite, les outils appelés, les règles de sécurité), jamais par un modèle. Une question dont le jeu n'attend rien affiche "for the PO". Un tour qui n'a jamais eu sa chance affiche "not answered" avec sa cause : "the provider failed", "timed out", "stopped" ou "interrupted" ; il est reposé, pas compté comme un échec.
- **La note de la PO** : 1 "Wrong", 2 "Partial", 3 "OK, could do better", 4 "OK", 5 "Excellent". Les touches 1 à 5 notent la réponse en cours ; recliquer la même note l'efface. Un commentaire peut être ajouté ("Comment"). La note et le commentaire s'enregistrent seuls ("saving…", "saved", "not saved" avec "retry" : le texte est gardé).

## Edit sessions

"Edit sessions" ouvre la feuille de toutes les sessions du jeu, la plus récemment travaillée d'abord, avec ses résultats ("Answered", "Code" : `<pass>✓ <partial>~ <fail>✗`, "Graded", "Mean grade"). Par session :

- "Rename" (sur place) et "Describe" / "Edit description" ;
- "Open in a chat", affiché "in A" à "in D" quand elle est déjà ouverte ;
- "Export · Markdown (to read)" et "Export · JSON (complete, with the model calls)" (`GET /console/bench/sessions/{id}/export?format=md|json`) ;
- "Copy session id" et "Copy name" ;
- "Delete" : retire la session, ses réponses, ses notes et ses remarques ; les runs et leurs appels de modèle restent. Une session qui tourne doit d'abord être arrêtée.

## Results

L'onglet "Results" lit des sessions de plusieurs jeux, modèle contre modèle. Il s'ouvre sur "Latest golden pass", ou sur des sessions choisies avec "Pick sessions" (un jeu, puis ses sessions, quatre au plus ; on peut aussi taper des identifiants de session, séparés par des virgules ou des espaces). Chaque partie se lit en "chart" ou en "table".

| Partie | Ce qu'elle montre |
|---|---|
| Tuiles "Each model over the pass" | Par modèle : taux de réussite, réponses données (avec le nombre sans réponse), médiane de secondes par réponse, jetons par réponse et la note de la PO (moyenne des notes, 1 à 5 ; le verdict du code reste à part). Une passe incomplète avertit "Incomplete pass: the rates read only what was answered." |
| "Why it missed" | Les contrôles échoués dans les réponses fail et partial, par modèle. Un clic sur une colonne liste les questions ; chacune ouvre sa session. |
| "Speed" | Médiane (p50) et p95 de secondes par réponse, calculées sur tous les tours répondus de la passe ensemble, et jetons en entrée et sortie. Les délais dépassés sont listés à part, hors des chiffres. |
| "Trend" | Le taux de réussite par version des jeux de référence, d'après la dernière session complète de chaque domaine. Un point creux est partiel. |
| "By layer" | Le taux de réussite par couche du jeu, et les garde-fous (ce que le code a refusé ou corrigé en route vers chaque réponse). |
| "Comparison" | Les côtés, question par question : "Model against model" lit la sélection ; "Sessions" met deux à quatre sessions côte à côte, A étant la référence (avant et après un prompt, un autre modèle, un autre jeu d'outils). Il montre les verdicts par côté, le taux par domaine ou couche, "What changed" (les questions dont le verdict diffère) et les notes de la PO. Un clic sur une colonne ou une ligne ouvre chaque réponse, sa trace et la note. |

Chaque chiffre est compté par le code à partir des réponses enregistrées. Écrit : rien ; Results lit `GET /console/bench/results` et `GET /console/bench/results/compare`.

## Depuis un terminal

Les mêmes jeux se lancent depuis un terminal, comme sessions du Bench (gardées dans `evals/runs/assistant-<heure>.json`) :

- `make bench-resolve [SOURCE=golden|golden:ranking|questions|focus|writes]` résout les jeux de référence sur les données d'aujourd'hui, sans appel au modèle ;
- `make eval-assistant [SET=…] [MODELS=local,mistral] [LIMIT=5] [REPEAT=3] [MODE=auto] [WRITES=1] [STRICT=1]` crée une session par modèle et pose le jeu ;
- `make eval-assistant SESSION=<id> [ONLY=not_pass|"q01 q05"]` repose dans cette session, sur son propre modèle (`ONLY` est un préréglage ou des questions ; `all` par défaut).

Un compte en lecture seule voit les actions grisées ("Read-only account: console actions are for admins") ; voir [Comptes en lecture seule](/fr/console/#comptes-en-lecture-seule).

Source : `web/app/console/bench/bench-page.tsx`, `web/components/bench/words/workbench.ts`, `web/components/bench/words/common.ts`, `web/components/bench/words/results.ts`, `web/components/bench/words/grading.ts`, `web/components/bench/results/`, `web/app/console/bench/rene/`, `api/app/bench/grade.py`, `api/app/bench/routes/` (`sessions.py`, `run.py`, `review.py`, `results.py`, `turns.py`), `Makefile` (`eval-assistant`, `bench-resolve`)
