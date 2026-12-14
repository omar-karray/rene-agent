---
title: Utilitaires
description: La page Utilities de la console, avec le sélecteur de stockage, les six vérifications et leurs équivalents make, et les évaluations d'étape.
sidebar:
  order: 110
---

La page Utilities (`/console/pipeline/utilities`) regroupe trois outils pour la personne qui pilote la console : un sélecteur du **backend de stockage** (l'endroit où les retours bruts et les exports sont archivés), six **vérifications** (« checks », des tests courts réussi ou échoué de la pile) et les **évaluations d'étape** (« step evals », des mesures de chaque étape du modèle sur des cas fixes). Son texte d'introduction dit : "The storage backend switch, then the stack's self-checks: model, connectors, storage, database, knowledge index and privacy, each the same Python as its `make *-check` target. Then the step evals: run, history and comparison of each model step's measure."

## Sélecteur du backend de stockage

Le bloc "Storage backend" dit : "Where raw feedback and exports are archived. Switch to the local folder if S3 stops answering; a restart or `make demo-reset` puts the default back." Le **backend S3** est le bucket auto-hébergé compatible S3 ; le **backend local** est un dossier sur le serveur de l'API.

| Contrôle ou élément | Ce qu'il fait |
|---|---|
| Bouton "S3" | Rend le backend S3 actif. |
| Bouton "Local folder" | Rend le dossier local actif. |
| Bouton actif | Dessiné plein ; les deux boutons sont désactivés pendant l'envoi d'un changement. |
| Liste des backends | Une ligne par backend : un point (vert quand son état est "ok", rouge sinon), son nom, son emplacement, son état, sa latence en millisecondes, et l'erreur s'il y en a une. |
| Ligne d'erreur | Le message renvoyé par l'API quand un changement a échoué. |

Pendant la lecture de l'état, un emplacement gris s'affiche. Une lecture en échec affiche le texte de l'erreur.

Écrit : change le backend de stockage actif du processus de l'API en cours. Le choix n'est pas enregistré sur disque : un redémarrage ou `make demo-reset` rétablit la valeur par défaut.

Points d'accès : `GET /health/storage` (état des deux backends et du backend actif, rafraîchi toutes les 30 secondes), `PUT /storage/active` avec `{backend}`.

## Vérifications

Le bloc "Checks" dit : "The same Python as the make targets, run inside copilot-api. Docker-level commands stay make-only (`up`, `demo-bake`, `demo-reset`, `docs-deploy`, `nuke`): the API runs in a container and never drives Docker." Six cellules, trois par ligne sur un grand écran, chacune avec le nom de la vérification, son équivalent make, un bouton, une courte description et son dernier rapport.

| Vérification | Équivalent make | Ce qu'elle contrôle |
|---|---|---|
| "Model" | `make llm-check` | La santé de chaque fournisseur, puis un vrai appel structuré sur le fournisseur actif, avec un texte fictif. |
| "Connectors" | `make connectors-check` | Un tour en lecture seule des clients Plane et Mailpit : projets, tickets, intake, courrier du support. |
| "Storage" | `make storage-check` | La santé des deux backends, puis un aller-retour écriture, lecture, liste, suppression sur le backend actif. |
| "Database" | `make db-check` | Le schéma à jour, le modèle d'embedding, les vecteurs et l'index HNSW, un point de reprise mis en pause puis repris. |
| "Knowledge index" | `make knowledge-check` | Les pages du wiki et du site de docs lues à l'instant face à l'index : sections périmées, manquantes et orphelines, une sonde plein texte. |
| "Privacy" | `make pii-check` | Chaque appel journalisé sur Mistral (le fournisseur cloud ; les appels du modèle auto-hébergé ne sont pas balayés, ils ne sont pas masqués) balayé à la recherche des noms, e-mails, téléphones et URL de nos équipes et de nos clients : 0 attendu. |

Chaque cellule a un bouton "Run" ("Checking" pendant l'exécution). Une vérification répond en quelques secondes.

Un relecteur peut lancer les contrôles qui ne font que lire ("Connectors", "Knowledge index", "Privacy"). "Model", "Storage" et "Database" appellent un modèle ou écrivent une sonde : leur bouton "Run" est grisé pour un relecteur, et l'API les refuse (HTTP 403).

| État d'une cellule | Ce qu'elle affiche |
|---|---|
| Jamais lancée | "Not run since the API started." Les rapports sont gardés dans la mémoire de l'API. |
| Rapport | Un point (vert ou rouge), "passed" ou "failed", l'âge et la durée, puis une ligne par test. |
| Une ligne de test | Un point ("ok", "fail" ou "not required"), le nom du test, sa durée et son détail. Un test "not required" est affiché à titre d'information (un fournisseur ou un backend inactif) et ne fait jamais échouer la vérification. |
| Refusée | "Refused. HTTP 409: ..." quand la même vérification tourne déjà. |
| Vérification du modèle bloquée | Le bouton est désactivé avec l'info-bulle "A run is using the model: check it once the run is done." pendant une exécution Analysis ou Prioritize. |

Écrit : la vérification "Model" fait un appel au modèle. La vérification "Storage" écrit, lit, liste et supprime un objet de test sur le backend actif. La vérification "Database" insère des vecteurs puis les annule, et crée un fil de point de reprise qu'elle supprime. Les vérifications "Connectors", "Knowledge index" et "Privacy" ne font que lire. Chacune garde son dernier rapport dans la mémoire de l'API.

Points d'accès : `POST /console/checks/{name}` avec `name` parmi `model`, `connectors`, `storage`, `database`, `knowledge`, `privacy` (quelques secondes ; 409 tant que la même vérification tourne, et pour `model` tant qu'une exécution utilise le modèle), `GET /console/checks` (le dernier rapport de chacune).

## Évaluations d'étape

Les **évaluations d'étape** mesurent chaque étape du modèle sur des cas fixes (ou sur les données vivantes), notées par le code. Le bloc "Step evals" dit : "Each model step measured on fixed cases (or the live data), scored by code. Run launches the same runner as its make line, inside copilot-api; every run, from make or from here, lands in one history."

Une ligne d'état sous le titre dit si le serveur de modèle auto-hébergé est libre : "Self-hosted server free: one local job at a time, Mistral runs are not limited." ou "Self-hosted server busy: <jobs>. Local runs wait; Mistral runs go." Le serveur auto-hébergé est un serveur de modèles compatible OpenAI (LM Studio sur un Mac mini dans la démo). Pendant sa lecture, la ligne affiche "Reading the self-hosted server's jobs…".

Les types sont regroupés sous cinq titres (Analysis, Backlog matching, Prioritization, Stories, Assistant), une carte par type, dans une grille :

| Identifiant | Titre | Appels au modèle | Équivalent make |
|---|---|---|---|
| `analysis.read` | Reading | 1 par élément ; 40 éléments par défaut | `make eval PROVIDER=local\|mistral LIMIT=40` |
| `analysis.cases` | Multi-need cases | 1 appel de lecture et 1 appel d'ancrage par cas | `make eval PROVIDER=local\|mistral CASES=1` |
| `analysis.grounding` | Grounding retrieval | 0 (embeddings seulement) | `make eval-grounding` |
| `analysis.themes` | Themes | 0, sur les données vivantes | `make eval-analysis` |
| `analysis.sweep` | Theme distance sweep | 0, sur les données vivantes | `make sweep-themes` |
| `match.shortlist` | Shortlist | 0, sur les données vivantes | `make eval-match VARIANT=shortlist` |
| `match.v2` | Judge (production) | 1 par brouillon qui a quelque chose à montrer | `make eval-match VARIANT=v2` |
| `match.<variante>` (seconde ligne) | Un juge antérieur figé, gardé comme référence du juge de production ; son id et sa ligne make sont sur sa carte | 1 par brouillon qui a quelque chose à montrer | `make eval-match VARIANT=<variante>` |
| `prioritization.assess` | Impact assessment | 1 par cas et par tour | `make eval-prioritization PROVIDER=local\|mistral KIND=assess` |
| `prioritization.moscow` | MoSCoW ceiling | 1 par cas et par tour | `make eval-prioritization PROVIDER=local\|mistral KIND=moscow` |
| `prioritization.explain` | « Pourquoi » rationale | 1 par cas et par tour | `make eval-prioritization PROVIDER=local\|mistral KIND=explain` |
| `stories.draft` | Story draft | 2 par cas (rédaction, puis critique) | `make eval-stories PROVIDER=local\|mistral KIND=draft` |
| `stories.critic` | INVEST critic | 1 par cas | `make eval-stories PROVIDER=local\|mistral KIND=critic` |
| `stories.estimate` | Relative estimate | 1 par story et par tour | `make eval-stories PROVIDER=local\|mistral KIND=estimate` |
| `assistant.intent` | Intent read (router) | Au plus 1 par cas et par tour (le code en lit certains sans appel ; une nouvelle tentative est un second appel) | `make eval-intent PROVIDER=local\|mistral REPEAT=n LIMIT=n` |
| `assistant.phrasing` | Intent read on the PO's typed style | Au plus 1 par cas et par tour | `make eval-phrasing PROVIDER=local\|mistral REPEAT=n LIMIT=n` |

Une nouvelle tentative ajoute un appel. Les types qui appellent un modèle prennent un fournisseur ("local" ou "mistral") ; les deux juges `match` tournent sur "local" seulement ; les types à 0 appel ne prennent aucun fournisseur. `REPEAT=n` (tours) est disponible sur les trois types `prioritization` et sur `stories.estimate` ; `LIMIT=n` sur `analysis.read`, les trois types `prioritization`, `stories.draft` et `stories.critic`. Les deux types `assistant` prennent `REPEAT` et `LIMIT`. Ils mesurent le routeur qui lit chaque message de la PO : l'intention juste (what-if, docs de René, changement, question), les arguments d'un what-if, l'action qu'un changement nomme, la part des lectures qui retombent sur la boucle de l'agent, et les secondes par lecture du modèle ; le second jeu est écrit comme la PO tape (sans accents, abréviations, fautes).

### La carte d'un type

| Élément | Ce qu'il montre ou fait |
|---|---|
| Titre et identifiant | Le titre du type et son identifiant en police de code. |
| Bouton "History" | Ouvre ou ferme l'historique du type sous son groupe. |
| Bouton "Run" | Ouvre le formulaire de lancement du type. |
| Mesure et coût | Un paragraphe sur ce que le type mesure, une ligne sur son coût. |
| "N cases, each with its why" | Ouvre la liste des cas : le fichier de cas, marqué "read-only", et chaque cas avec son pourquoi, et "(sample answer, not measured)" quand c'est le cas. "measured on the live data" le remplace pour les types sans fichier de cas. |
| Dernière exécution | Un point d'état, le numéro, l'âge, la source (make, console ou importée), le modèle et jusqu'à trois chiffres clés. "No run recorded." s'il n'y en a pas. |
| Ligne make | La commande make du type. |

### Lancer une évaluation d'étape

Le formulaire de "Run" contient les paramètres que le type accepte.

| Champ | Ce qu'il fait |
|---|---|
| "Provider" | Liste parmi les fournisseurs que le type accepte. |
| "Repeat" | Des tours sur les mêmes cas, pour mesurer la stabilité (info-bulle "Rounds over the same cases: the stability"). De 1 à 10. |
| "Limit" | Les n premiers cas, toujours les mêmes, ou "all" (info-bulle "The first n cases (always the same), or « all »"). Le texte indicatif montre la valeur par défaut. |
| "No parameter." | Affiché pour les types qui n'en ont aucun. |
| Ligne de coût | "N model calls (a retry adds one)" ou "0 calls: scored by code". |
| Ligne d'avertissement | La raison pour laquelle un lancement ne peut pas démarrer (une valeur invalide, ou le serveur auto-hébergé occupé pour un run local). |
| Bouton "Start" | Lance l'exécution. Désactivé pendant l'envoi, si invalide ou en attente. |
| Bouton "Cancel" | Ferme le formulaire. |

Un lancement refusé affiche "Refused. HTTP <code>: ..." sous le formulaire. L'API répond 409 avec la raison quand le serveur auto-hébergé est occupé (types locaux seulement) et 422 pour un paramètre que le type n'accepte pas.

Écrit : "Start" ouvre une ligne dans l'historique des évaluations, démarre le lanceur du type dans `copilot-api` et fait les appels au modèle du type sur le fournisseur choisi.

### Historique, une exécution et comparaison

Le bouton "History" ouvre "History · <titre>", un tableau de toutes les exécutions du type (venues de make, de la console ou d'un import), la plus récente d'abord, interrogé toutes les 3 secondes pendant qu'une exécution tourne.

| Colonne | Contenu |
|---|---|
| (case à cocher) | "Compare run <id>" : cocher deux exécutions pour les comparer. |
| "Run" | Le numéro, l'âge, la source et les paramètres. |
| "Status" | L'un de `running`, `done`, `failed`, `stopped`, `interrupted`, avec l'erreur le cas échéant. |
| "Model · prompts" | Le fournisseur, le modèle et les versions de prompt utilisés. |
| "Headlines" | Les chiffres clés du type (taux, comptes, rapports). |
| "Cost" | Les appels au modèle, les tokens et le temps de l'exécution. |
| (bouton "Stop") | Arrête une exécution en cours lancée depuis la console. |

Cliquer une exécution ouvre "Run #<n>" : son modèle, ses prompts, ses paramètres, son coût, les chiffres clés, puis un tableau "Case / Right / Rounds" avec le résultat de chaque cas ("ok/of", ou "unscored"), ou "No case recorded." Cocher deux exécutions affiche "#<avant> → #<après>" : si les prompts ou le modèle ont changé ("Same prompts." et "Same model." sinon), un tableau "Headline / Before / After / Delta" coloré selon mieux ou moins bien, et le nombre de cas inchangés suivi des cas qui ont bougé (gained, lost, new, gone, unscored). Messages : "No run of this kind yet.", "Stop refused. ...".

Écrit : "Stop" écrit l'état `stopped` et arrête le lanceur. Il est refusé (409) pour une exécution que ce processus de l'API ne pilote pas, comme une exécution lancée par make, qu'on arrête dans son terminal. Chaque lecture marque d'abord comme `interrupted` les exécutions dont le propriétaire a disparu.

Points d'accès : `GET /console/evals/kinds`, `GET /console/evals/kinds/{kind}/cases`, `GET /console/evals/local`, `POST /console/evals/runs` avec `{kind, provider?, repeat?, limit?}` (202), `POST /console/evals/runs/{id}/stop`, `GET /console/evals/runs?kind=`, `GET /console/evals/runs/{id}`, `GET /console/evals/compare?before=&after=` (422 pour deux types différents).

Source : `web/app/console/pipeline/utilities/page.tsx`, `web/app/console/pipeline/utilities/step-evals.tsx`, `web/app/console/pipeline/utilities/evals-api.ts`, `web/app/console/_components/storage-switch.tsx`, `web/app/console/runs/checks.tsx`, `web/app/console/runs/actions.ts`, `api/app/console/checks.py`, `api/app/evalruns/kinds.py`, `api/app/evalruns/routes.py`, `api/app/console/privacy.py`
