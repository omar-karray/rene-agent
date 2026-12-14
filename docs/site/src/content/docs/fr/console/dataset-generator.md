---
title: Générateur de jeu de données
description: Ce que produit le générateur de jeu de données, ce que fait chaque champ de son formulaire, où un lot est stocké, et comment relire puis charger les éléments dans les canaux de René.
sidebar:
  order: 140
---

La page « Dataset generator » de la console (`/console/generate`) rédige des retours clients fictifs pour l'entreprise de démonstration Cadenza, laisse la PO relire chaque élément, puis charge les éléments acceptés dans les canaux que René lit. C'est un outil de développement hors de René : la page porte l'étiquette "dev tool · outside René".

La page affiche le texte "Drafts more fictional Cadenza feedback from the canon (world, wiki, writing guide) on the cloud model. It never reads René's data and never changes the wiki or Cadenza's features; new companies and people are invented on `.test` domains. Review each item and load the accepted ones into their channels: Ingest starts by itself, then run the analysis from here."

## Ce que génère le générateur de jeu de données

Le générateur produit un lot de retours clients fictifs : e-mails, tickets d'intake Plane, commentaires sous des éléments du backlog et messages in-app. Le code planifie chaque élément à partir d'un numéro de graine : son canal, son genre (demande de fonctionnalité, bug, question, éloge, ux, risque de départ), son entreprise, son module, sa date et sa longueur. Le modèle cloud (l'API Mistral) écrit seulement le texte, un objet quand le canal en a un, le besoin exprimé en une phrase et l'élément du backlog qui le couvre. Le modèle ne voit que le canon : le monde fictif, le wiki et le guide d'écriture, plus l'instruction facultative de la PO. Il ne voit jamais la base de René.

Un lot est un jeu de retours pour les tests. Les nouvelles entreprises et personnes sont inventées sur des domaines `.test` : un élément généré ne porte donc jamais d'adresse réelle.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Du formulaire aux canaux de René
  accDescr: Le code planifie les éléments, le modèle les rédige, le code les vérifie et écrit un fichier de lot. La PO relit les éléments, charge les acceptés dans leurs canaux, puis l'ingestion les lit.
  form[Formulaire et graine]
  plan[Planifier les éléments<br/>code]
  draft[Rédiger les textes<br/>modèle cloud]
  check[Vérifier les brouillons<br/>code]
  file[Fichier de lot<br/>seed/generated/]
  review[La PO accepte, édite ou rejette]
  load[Charger les acceptés]
  channels[Mailpit, Plane, stockage]
  ingest[Ingestion]
  form --> plan --> draft --> check --> file --> review --> load --> channels --> ingest
  class form,file src
  class plan,check,load,ingest step
  class draft,channels ext
  class review po
```

<figcaption>Le code planifie et vérifie ; le modèle écrit seulement le texte ; rien n'entre dans un canal avant que la PO l'accepte.</figcaption>
</figure>

La génération s'exécute en six étapes, affichées en direct sous le formulaire :

| Étape | Qui l'exécute | Ce qu'elle fait |
|---|---|---|
| `plan` | code | Un emplacement par élément, déterministe à partir de la graine. |
| `context` | code | Pour chaque emplacement, la page wiki et le backlog de son module, la persona de l'auteur et, pour un commentaire, l'élément sous lequel il est posté. |
| `invent_companies` | modèle | Noms, secteurs, villes, domaines `.test` et personnes des nouvelles entreprises. "not needed" quand aucun élément n'en demande. |
| `draft` | modèle | Un appel structuré par élément, en parallèle. La barre de progression compte les brouillons. |
| `check` | code | Refuse un brouillon avec un vrai nom, une adresse, une URL, un téléphone, une mauvaise langue, une mauvaise longueur ou un quasi-doublon. Un brouillon refusé repart au modèle une fois avec les raisons ; un second échec écarte l'élément. |
| `write` | code | Écrit le fichier de lot avec les étiquettes que le code a déduites de chaque emplacement. |

Les états d'étape sont "waiting", "running", "done", "failed" et "not needed".

## Paramètres du formulaire du générateur

Le formulaire est la carte "New batch". Son sous-titre indique "Code plans every item from the seed (channel, kind, company, module, date); the model only writes the text." En haut à droite, "writes with" précède une pastille ambre avec le modèle. Le modèle se choisit dans "Assignments" ([Affectations](/fr/console/assignments/)), qui ne liste que des modèles Mistral : le générateur écrit sur le modèle cloud, derrière le masquage. Un compte en lecture seule voit les actions du formulaire grisées avec l'info-bulle "Admins only: this account is read-only". Les champs :

| Champ | Contrôle | Signification |
|---|---|---|
| "Items" | nombre, 1 à 30 (indice "1 to 30") | Nombre d'éléments à générer. Par défaut 5. |
| "Injections" | nombre, 0 à 5 (indice "flagged suspicious_instruction") | Nombre d'éléments qui contiennent une consigne adressée à l'IA, pour tester la garde. Par défaut 0. Ne doit pas dépasser "Items". |
| "Window" | nombre, 1 à 56 (indice "days before DEMO_NOW") | Les éléments générés sont datés dans cette fenêtre de jours avant l'horloge de démo. Par défaut 14. |
| "Seed" | nombre, 0 et plus (indice "same seed, same plan") | La graine du plan. Un bouton "Random seed" en tire une au hasard. Par défaut 1. |
| "New companies · N %" | curseur, 0 à 100 par pas de 10 (indice "share of items from invented companies (.test domains)") | La part des éléments issus d'entreprises inventées. Par défaut 30 %. |
| "Channels" | commutateur "auto" ou "custom" | "auto" reprend le mélange du jeu de données figé, affiché en pourcentages (E-mail, Plane intake, Plane comment, In-app). "custom" affiche un poids par canal. Les poids sont relatifs, pas des effectifs. |
| "Kinds" | commutateur "auto" ou "custom" | Pareil pour les genres : `feature_request`, `bug`, `question`, `praise`, `ux`, `churn_risk`. |
| "Focus modules" | une pastille à bascule par module produit | Restreint les éléments aux modules choisis. L'étiquette à droite indique "none: all modules" ou "N chosen". Survoler une pastille affiche l'identifiant et le statut du module. |
| "Instruction (optional) · n/500" | zone de texte, 500 caractères au plus | Une phrase libre, en français, qui oriente ce que le modèle écrit. Le code planifie toujours genre, canal, module et étiquettes. Le texte ne contient ni adresse, ni URL, ni téléphone. |
| exemples d'instruction | trois pastilles en pointillés | Un clic copie une phrase d'exemple dans le champ d'instruction. |

Le bouton d'envoi indique "Generate N items" (au singulier pour un). Writes: appelle le fournisseur de modèle cloud (API Mistral) et écrit un fichier de lot dans `seed/generated/`. Le texte sous le bouton dit "Only the canon and your instruction are sent: world, wiki, writing guide. Never René's data." ou la raison pour laquelle le bouton est désactivé :

- "The cloud model is not configured: MISTRAL_API_KEY in .env."
- "More injection items than items."
- "The instruction is longer than 500 characters."
- "A generation is running." (une seule génération à la fois)

La page appelle `GET /console/generate/options` pour construire le formulaire, `POST /console/generate` pour lancer un lot (réponse 202 ; 409 si une autre génération tourne, 422 pour un module inconnu, 503 si le modèle cloud n'est pas configuré) et `GET /console/generate/job` toutes les 0,7 seconde pendant l'exécution. Si le lancement échoue, le message d'erreur s'affiche sous le bouton.

Sous le formulaire, dès qu'un lot existe, un bandeau montre le nom du lot, un état ("running" pendant le travail, "written" une fois terminé, "failed" s'il s'est arrêté), le nombre d'éléments et la graine, puis les six étapes avec leur durée.

La même génération se lance depuis un terminal : `uv run python -m app.seedgen --count 5 --seed 7` dans `api/` (demande `MISTRAL_API_KEY` ; écrit le lot sans relecture).

## Où va la sortie du générateur

Chaque génération écrit un fichier YAML, `seed/generated/<batch>.yaml`, nommé `gen-<date>-<heure>-<tag>`. Le fichier contient tout ce qu'il faut pour juger et reproduire le lot : les réglages et la graine, le modèle et les versions de prompt, les nombres de jetons rapportés par le fournisseur, les entreprises inventées, chaque élément avec ses étiquettes prévues, les éléments écartés par les vérifications et pourquoi, et l'état de relecture de la PO. Les écritures sont atomiques : un plantage ne laisse jamais un lot à moitié écrit. L'état de relecture vit dans le fichier, donc un rechargement de la page le conserve. Tant qu'aucun lot n'existe, la page affiche "No batch yet. Generate one above; it is written to `seed/generated/`."

Les identifiants d'éléments ressemblent à `GEN-<tag>-<n>` et ceux des entreprises inventées à `GACC-<tag>-<n>`. Dans Plane, un élément chargé se reconnaît à sa source `cadenza-generated`.

## Relire les éléments générés

La carte "Review" s'ouvre sur le lot le plus récent. Son en-tête contient :

| Contrôle | Ce qu'il fait |
|---|---|
| sélecteur "Batch" | Choisit un fichier de lot. Chaque option indique `<batch> · <n> items · <n> accepted`, plus `· <n> loaded` quand certains sont chargés. |
| compteurs | Le nombre d'éléments acceptés, rejetés et en attente. |
| "Load accepted (N)" | Ouvre la boîte de chargement. Désactivé tant qu'aucun élément accepté n'attend. Writes : voir « Charger les éléments acceptés » ci-dessous. |

Sous l'en-tête, un bandeau montre la pastille du modèle, le nombre d'appels, les jetons ("`<n>` in · `<n>` out", ou "tokens not reported"), la durée, la graine, le nombre d'injections, la part de nouvelles entreprises et les versions de prompt utilisées. Quand le lot avait une instruction, elle s'affiche à côté de l'étiquette "Instruction". Un bloc "New companies (fictional)" liste chaque entreprise inventée avec son secteur, sa ville, son domaine, son offre, ses sièges et son revenu mensuel, et un bloc "Dropped by the checks (twice)" liste les éléments qui ont échoué aux deux tentatives et pourquoi. Si tous les éléments ont été écartés, la page indique "Every item of this batch was dropped by the checks."

La colonne de gauche liste les éléments : un point coloré pour l'état de relecture (pending, accepted, rejected), l'identifiant, le canal, le genre, une icône « chargé », un point d'alerte et les deux premières lignes du texte. Le panneau de droite montre l'élément choisi :

| Partie | Contenu |
|---|---|
| badges | Le canal, le genre, des drapeaux tels que `suspicious_instruction`, "redrafted" (a passé les vérifications au second brouillon) et "edited". |
| état | L'état de relecture, ou "loaded" avec l'heure du chargement. |
| faits | "Expected outcome", "Module", "Account" (marqué "new" pour une entreprise inventée), "Segment", "Author", "Role", "Written" (jours et heure), "Sentiment · urgency", "Words" (nombre face à la plage permise, en rouge hors plage) et "Backlog match". |
| "Need" | Le besoin exprimé par l'élément, en une phrase. |
| alertes | Les constats des vérifications, dans une liste ambre. |
| texte | L'objet et le corps, ou l'élément visé par le commentaire. |

Les boutons de décision d'un élément :

| Bouton | Effet |
|---|---|
| "Accept" | Marque l'élément accepté et passe au prochain élément en attente. Writes: l'état de relecture dans le fichier de lot (`PUT /console/generate/batches/{batch}/items/{item}`). |
| "Reject" | Le marque rejeté. Writes: l'état de relecture dans le fichier de lot. |
| "Edit" | Ouvre l'objet ("Subject") et le corps ("Body") en édition. La note indique "Saving runs the checks again; what they find shows as warnings." |
| "Save and accept" | Enregistre la modification et accepte. Writes: le texte modifié et son état dans le fichier de lot. |
| "Cancel edit" | Quitte l'édition sans enregistrer. |
| "Reset" | Remet l'élément en attente. Writes: l'état de relecture dans le fichier de lot. |

Un élément chargé est verrouillé : la page affiche "Loaded into its channel: the text stays as sent." et l'API répond 409 à toute modification. Un enregistrement qui échoue affiche "Not saved: <message>".

## Charger les éléments acceptés

"Load accepted (N)" ouvre une boîte intitulée "Load N accepted items?" (au singulier pour un). Elle explique : "Each goes to its channel the way a customer would send it, tagged `cadenza-generated`. Idempotent: what is already there is kept." Elle liste ce qui va où : "accounts" (les nouvelles entreprises, d'abord dans la base de René) et, par canal, un effectif avec sa destination :

| Canal | Destination |
|---|---|
| `email` | un e-mail vers la boîte de support (Mailpit) |
| `intake` | un ticket d'intake Plane |
| `comment` | un commentaire Plane sous son élément du backlog |
| `inapp` | un dépôt in-app dans le stockage |

La boîte ajoute "Ingest then starts by itself; the analysis waits for your go." Ses boutons sont "Cancel" et "Load". Writes: les nouveaux comptes dans la base de René, puis les e-mails dans Mailpit, les tickets et commentaires dans Plane et les dépôts dans le stockage (`POST /console/generate/batches/{batch}/load`) ; elle lance ensuite un run d'ingestion et consigne le chargement dans le flux d'activité.

Le chargement est refusé tant qu'une ingestion, une analyse, un run de priorisation ou une génération tourne (409), quand le projet Plane ou un élément du backlog manque (503, lancer `make seed`) et quand Plane, Mailpit, le stockage ou la base échoue en cours de route (502 ; ce qui est écrit reste, et le chargement suivant écrit le reste). Un refus affiche "Load refused: <message>".

Après un chargement réussi, la page affiche un encadré vert avec le total ("N items in their channels"), les écritures par canal (`accounts +n`, puis chaque canal, avec "(n already)" pour les éléments déjà présents) et une ligne qui indique quel run d'ingestion lit les éléments. Quand l'ingestion n'a pas pu démarrer, la ligne dit pourquoi et renvoie à la page Runs.

Dessous, l'ingestion en direct apparaît dans un panneau "Ingest #<n>" avec un badge "running", "done" ou "failed", un lien "steps and calls in Runs" et le rapport d'ingestion à la fin. Un bouton "Lancer l'analyse" démarre l'analyse des nouveaux retours. Writes: démarre le run d'analyse (`POST /analysis/run`), qui lit chaque nouveau retour sur le modèle affecté à Analysis et écrit des demandes et des thèmes. Quand l'analyse a créé ou modifié des demandes, une priorisation démarre toute seule après elle, comme sa propre exécution. Le bouton est désactivé avec la raison "Waits for the ingest to finish.", "The ingest failed: see its error above, then run it from the Runs page.", "A run is going on: one at a time." ou "Checking what runs…". L'analyse s'affiche ensuite dans un second panneau "Analysis #<n>" avec la même vue en direct. Un refus affiche "Analysis refused. HTTP <status>: <message>". La ligne propre du panneau dit que Prioritize reste sur la page Runs ; c'est périmé, puisque l'analyse enchaîne une priorisation.

## Lien avec « Recevoir un retour client » de Flux

L'écran Flux du produit a son propre bouton, « Recevoir un retour client », qui utilise le même générateur pour un seul élément. L'élément est daté de maintenant (l'horloge réelle, pas `DEMO_NOW`), est écrit par le générateur ou par le testeur, est relu, part dans son canal, est lu par l'ingestion, puis reste non lu ou part dans l'analyse. Il est ouvert aux administrateurs et aux relecteurs ; le générateur de la console reste réservé aux administrateurs. Il a sa propre pastille de modèle, qui propose les modèles vérifiés du catalogue (auto-hébergés compris, un modèle cloud derrière le masquage). Un seul flux de Flux tourne à la fois, et il est refusé tant qu'une génération de la console, un chargement, une ingestion, une analyse ou une priorisation tourne.


Source: `web/app/console/generate/page.tsx`, `web/app/console/generate/generate-page.tsx`, `web/app/console/generate/generate-form.tsx`, `web/app/console/generate/batch-review.tsx`, `web/app/console/generate/after-load.tsx`, `web/app/console/generate/api.ts`, `api/app/seedgen/routes.py`, `api/app/seedgen/graph.py`, `api/app/seedgen/plan.py`, `api/app/seedgen/batch.py`, `api/app/seedgen/checks.py`, `api/app/seedgen/__main__.py`
