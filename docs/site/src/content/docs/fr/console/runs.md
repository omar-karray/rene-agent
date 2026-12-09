---
title: "Exécutions et graphes"
description: "Comment parcourir l'historique des exécutions, inspecter les nœuds et les appels au modèle d'une exécution, et lire les graphes."
sidebar:
  order: 90
---

<!-- to write: opening paragraph: what this page answers and who it is for (console user, developer) -->

## Historique des exécutions

<!-- to write: the Runs tab -->

## Les nœuds d'une exécution

<!-- to write: node view -->

## Le journal des appels

<!-- to write: each model call, rendered instructions -->

## Vivacité

<!-- to write: how a stuck run is told -->

## L'onglet Graphs

<!-- to write: the graphs -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

La page Runs (`/console/runs`) est l'endroit où l'on lance et suit le pipeline. De haut en bas : le **lanceur**, la
**vue en direct** du passage en cours, les **vérifications** (voir [Système](/fr/console/architecture/#vérifications)), la
comparaison avec le passage précédent (voir [Effacer et comparer](/fr/console/reset-analysis/)), puis trois
onglets : « Runs » (l'historique), « Graphs » (voir [Graphes](/fr/console/runs/)) et « Data ». L'onglet ouvert est
dans l'adresse (`?tab=`), si bien qu'une vue peut se partager par un lien.

#### Le lanceur

Le lanceur présente le pipeline comme les deux entrées de René, puis ce qui est construit dessus :

| Groupe | Action | Ce qu'elle fait | Modèle |
|---|---|---|---|
| Feedback | « Seed » | Écrit le jeu de données fictif de Cadenza dans les canaux (comptes, stockage, Mailpit, Plane), comme `make seed`. Demande confirmation ; relancée, elle ne crée rien. | non |
| Feedback | « Ingest » | Lit les quatre canaux (Mailpit, l'intake et les commentaires de Plane, les dépôts in-app) dans la table des retours. Relancée, elle n'ajoute rien. | non |
| Knowledge | « Knowledge index » → « Rebuild » | Découpe le wiki de Cadenza et ce site en sections et calcule le vecteur des seules sections nouvelles ou modifiées. | vecteurs seulement |
| Built on them | « Reset analysis » | Efface ce que René a dérivé, garde les retours. Demande confirmation. Voir [Effacer et comparer](/fr/console/reset-analysis/). | non |
| Built on them | « Analysis » | Fait lire chaque nouveau retour par le modèle, vérifie et vectorise ce qu'il a trouvé. | oui |
| Built on them | « Prioritize » | Fait évaluer l'Impact de chaque demande par le modèle, calcule le RICE dans le code, propose un MoSCoW, explique le rang. | oui |

Chaque action affiche une ligne sur ce qu'elle fait, le modèle qu'elle utilisera (ou « no model »), son dernier
passage (numéro, ancienneté, durée, résultat en une ligne) et un bouton « Run ».

**Une action à la fois.** Tant qu'un passage tourne, lancé ici, depuis un écran du produit ou par un autre appel à
l'API, chaque bouton « Run » attend. La raison est pratique : le serveur de modèles auto-hébergé sert un appel à la
fois, et un effacement supprime ce qu'écrivent l'analyse et la priorisation. L'API applique la même règle de son côté
et répond `409` à un passage qui en chevaucherait un autre ; le lanceur affiche le refus en clair.

**Le modèle est vérifié d'abord.** L'analyse et la priorisation sont refusées dans le lanceur, avant tout appel à
l'API, quand le modèle actif ne peut pas tourner : non configuré, injoignable, ou le fournisseur cloud, qui reste
verrouillé pour René tant que les données personnelles ne sont pas masquées. Le refus dit pourquoi.

#### La vue en direct

Un passage lancé depuis le lanceur ou depuis un écran du produit est suivi en direct sous les actions, comme un
terminal montre une longue tâche. Une page rechargée retrouve le passage en cours et le suit de nouveau.

- **Une ligne d'en-tête** : qui travaille et sur quel modèle (« René · *modèle* · analysing »), puis des compteurs
  calculés à partir des événements du passage : temps écoulé, appels au modèle, tokens en entrée et en sortie, durée
  par appel, relances et erreurs.
- **Le graphe du passage, en direct.** Chaque étape est dessinée comme une sphère portant son nom dans le code,
  violette quand elle appelle le modèle, grise quand seul le code travaille. L'étape en cours est allumée, les étapes
  finies affichent leur durée, les arêtes prises sont tracées plus sombres, une boucle montre où elle en est
  (« 125 / 361 ») avec son rythme par minute et le temps restant, et chaque appel au modèle envoie une pulsation
  depuis son étape : ambre pour une relance, rouge pour un échec. L'analyse, la priorisation, l'ingestion et l'index de
  connaissances ont une disposition dessinée à la main ; les autres passages affichent une ligne par étape. Avec les
  animations réduites, rien ne bouge et les compteurs disent la même chose.
- **Un journal en direct**, une ligne par étape qui commence ou finit et une par appel au modèle (numéro, étape,
  modèle, secondes, tokens, issue). Il suit la ligne la plus récente, sauf si l'on remonte. Un clic sur une étape du
  graphe filtre le journal sur cette étape ; un clic sur une ligne d'appel ouvre le prompt et la réponse de cet appel
  depuis le journal des appels.
- **Le résultat** à la fin du passage : ce que chaque canal a ajouté (ingest), ce que chaque cible a reçu (seed), ce
  qui a été effacé (reset), les sections ajoutées, modifiées et supprimées (index de connaissances).

**En dessous.** Le passage publie une trace d'événements (`api/app/runtime/trace.py`) : une étape commencée, une
étape finie avec sa durée et ses comptes, un appel au modèle avec son numéro, son modèle, ses secondes et ses tokens.
**Des noms et des nombres seulement** : aucun texte client, aucun prompt, aucune réponse ne passe par la trace ; ils
restent dans le journal des appels, lu à la demande. La trace est gardée dans la mémoire de l'API et servie à
`GET /runs/{id}/trace` ; un onglet ouvert en retard reçoit chaque événement depuis le premier, et dessine donc la même
image. Un passage lancé en ligne de commande (`make analysis`) tourne dans un autre processus et n'a pas de vue en
direct : il apparaît dans l'historique quand il se termine.

#### L'historique des passages

L'onglet « Runs » liste chaque passage, du plus récent au plus ancien, quelle que soit son origine (ce lanceur, un
écran du produit, une cible `make`, LangGraph Studio) : son numéro, son graphe, son modèle, son heure de début, sa
durée et un résultat en une ligne (« 24/24 scored, 24 explained »). Un clic sur un passage ouvre ses **étapes** :
pour chacune, combien de fois elle a tourné, son temps total avec une barre, ses appels au modèle et ses erreurs. Les
`stats` brutes du passage sont à un clic de plus.

Un clic sur le **nombre d'appels** d'une étape ouvre son **journal des appels** : chaque appel de cette étape, dans
l'ordre, vingt par page. Chaque appel affiche son numéro, sa durée, ses tokens en entrée et en sortie, et signale une
relance ou une erreur ; ouvert, il montre les instructions (le prompt système, stocké une fois par texte distinct),
chaque message **tel que le fournisseur l'a reçu**, et la réponse telle que le modèle l'a écrite (en violet) ou
l'erreur. Chaque appel nomme aussi les fichiers de prompt qu'il a utilisés, avec un lien vers la page
[Prompts](/fr/console/prompts/).

« Tel que le fournisseur l'a reçu » est à prendre au pied de la lettre : le journal est écrit par un callback du
modèle de chat lui-même (`api/app/runtime/calls.py`), après que le client LLM a appliqué le masquage pour un
fournisseur cloud. Il montre ce qui a quitté la machine, pas ce que le code voulait envoyer. C'est la seule vue qui
contient du texte client ; elle est lue depuis notre propre base de données et n'est envoyée nulle part.

#### Passages vivants, passages interrompus

La ligne d'un passage ne dit rien de son processus : un passage tué par le redémarrage d'un conteneur n'écrit jamais
sa fin, et ressemble à un passage encore en cours. Chaque passage tient donc un verrou consultatif Postgres sur une
connexion à lui, pris dans la transaction même qui crée sa ligne, tant qu'il vit (`api/app/db/runs.py`,
[ADR-056](/fr/core/)). Quoi qui arrête le processus, Postgres libère le verrou aussitôt. « Ce passage
tourne-t-il encore ? » devient « son verrou est-il tenu ? ».

Les passages dont personne ne tient le verrou sont **fermés comme interrompus** : au démarrage de l'API, et chaque
fois qu'une commande cherche les passages en cours (`make reanalyze`, le recalcul des vecteurs). L'historique les
montre alors en échec, avec « interrupted: its process or task ended before the run finished », et ils ne bloquent
plus rien. Avant cela, un passage tué par un redémarrage comptait comme en cours pendant une heure au plus, et
bloquait l'effacement pendant ce temps.

#### L'onglet « Data »

Ce que contient le pipeline maintenant, compté par Postgres : les retours collectés, lus par le modèle, vectorisés,
rangés dans un thème, et signalés (un texte adressé à une IA) ; les retours par canal et par type ; puis les thèmes,
leur taille comptée par le code, leurs noms et résumés écrits par le modèle (en violet, en français).
