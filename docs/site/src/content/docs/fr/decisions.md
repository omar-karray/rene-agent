---
title: Décisions d'architecture
description: Chaque choix structurant, ses raisons, les alternatives écartées et le compromis accepté.
---

Chaque choix structurant est consigné sous forme de décision courte (ADR) : la décision, pourquoi, les alternatives
écartées, et quand la revoir. Les décisions remplacées restent visibles : elles font partie de l'histoire.

## L'agent

**ADR-001 · FastAPI et LangGraph pour l'agent.**
Des graphes explicites donnent des étapes inspectables, une pause humaine persistée et le streaming.
*Écartés :* des chaînes LangChain simples (pas de pause humaine persistée), CrewAI ou un système multi-agents (opaque,
disproportionné). *À revoir si* les graphes restent linéaires, sans pause.

**ADR-002 · Des workflows plutôt que des agents autonomes pour les trois fonctions principales.**
Prévisibles, testables et robustes sur de petits modèles locaux. L'appel d'outils libre est réservé à la
conversation. *Écarté :* un agent unique qui fait tout (JSON instable, démo difficile à fiabiliser).
*Compromis :* moins de souplesse ; une mesure comparative avec un agent libre est prévue
([spikes](/fr/foundations/spikes/)).

**ADR-003 · Le LLM lit, le code calcule.**
RICE, portée, confiance et tendances sont du Python pur : reproductibles, explicables, testés. Le modèle ne fait que
les jugements (impact, formulation), avec une grille et des citations.

**ADR-008 · Validation humaine avant toute écriture dans le backlog.**
Le PO reste le décideur ; l'agent propose et justifie.

**ADR-039 · Le modèle juge une fois ; le code reclasse ; le PO corrige les entrées du modèle.**
Un passage de priorisation enregistre chaque jugement du modèle ; le classement est ensuite recalculé par le code,
instantanément, pour toute lentille stratégique et toute correction. Le PO corrige l'Impact, l'effort et le plafond
MoSCoW ; la portée et la confiance sont comptées à partir des retours et ne changent qu'avec eux. Une explication
écrite pour un autre classement est signalée. *Écarté :* rappeler le modèle à chaque changement (lent, et le
classement bougerait au hasard).

**ADR-042 · Tri des bugs : trois gravités à partir de deux critères comptés en comptes ; l'ancienneté montrée, jamais un niveau.**
Une demande de type bug n'est jamais classée par RICE ; le code lui donne une gravité à partir de ses signalements de
bug, comptés en comptes, jamais en messages. Bloquant : au moins 2 comptes ont envoyé un signalement d'urgence 3, le
haut de l'échelle de l'extraction. Large : au moins 5 comptes le signalent, ou l'un d'eux est un compte enterprise.
S1 = les deux, S2 = l'un, S3 = aucun ; les seuils sont la politique du PO, dans le fichier de stratégie. Un
signalement repéré comme instructions à une IA est écarté et listé ; un signalement sans compte compte comme un
signalement, pas comme un compte. Le premier et le dernier signalement et les 14 derniers jours sont montrés à côté du
niveau, sans jamais entrer dans son calcul : un bug dont personne n'a parlé récemment n'est pas moins cassé. Calculé à
la lecture (`GET /triage`), à l'horloge de démo, sans appel au modèle et sans rien enregistrer ; les deux écrans le
lisent. Mesuré à la date de démo : push Android S1 (5 comptes bloqués, 6 comptes), webhooks S2, photos iPad et
invitations S3, les mêmes un jour avant ou après, après `make demo-reset` et sur les étiquettes du jeu de données.
*Écartés :* une gravité donnée par le modèle (compter revient au code), une urgence moyenne (un compte bruyant la fait
bouger), un quatrième niveau pour les bugs silencieux depuis 14 jours (il faisait changer de niveau le bug des
invitations à un jour près de la date de démo). *Compromis :* « large » tient à un compte pour Android ; 11
signalements de bug n'appartiennent à aucune demande et ne sont pas triés, dont les 6 du bug du serveur MCP ; le PO ne
peut pas corriger une gravité. Voir [Comprendre les retours](/fr/product/understand/#le-tri-des-bugs-construit).

**ADR-038 · Une seule pause pour le PO, et l'identifiant externe de Plane contre les doublons.**
Le graphe des stories s'arrête une fois, sur la story rédigée ; le PO la valide (modifiée ou non), la rejette ou en
demande une autre. Le work item créé dans Plane porte un identifiant externe propre à la story : l'agent le cherche
avant de créer, et Plane refuse un doublon. Une reprise après une panne retrouve donc le work item au lieu d'en créer un
second. Le PO modifie les mots, jamais la liste des preuves. *Écarté :* se fier seulement à notre propre base (elle ne
voit pas un work item dont la réponse s'est perdue). *Compromis :* la critique INVEST et l'estimation viendront
s'insérer avant la pause.

## Les modèles de langage

**ADR-004 · Modèle local ou cloud, au choix.** *(Complétée par les ADR-019, 020 et 024.)*
Souveraineté des données et coût (les retours sont des données clients), plus une solution de repli pour la démo.
La comparaison est *mesurée*, pas affirmée. Le modèle cloud est un identifiant daté et épinglé
(`mistral-medium-2604`, choisi après le spike).

**ADR-019 · Le modèle local tourne sur un Mac mini dédié.**
L'ordinateur de démo garde sa mémoire pour Plane ; le Mac mini sert le modèle sur le réseau local, sans mise en veille
ni déchargement. *Risque :* une dépendance réseau sur le lieu de la démo, couverte par l'échelle de repli (cloud,
partage de connexion, rejeu). *À revoir si* le débit mesuré ne passe pas le seuil fixé (il l'a passé).

**ADR-020 · Embeddings calculés dans le processus de l'API.**
Indépendants du modèle de conversation : pas de conflit de dimensions, pas de recalcul en changeant de modèle, aucun
texte client envoyé à une API cloud, pas de dépendance au Mac mini pour l'ingestion. *Amendement après mesure :*
`embeddinggemma-300m` plutôt que MiniLM (meilleure pureté de thème, textes plus longs). *Compromis :* 75 s de calcul
pour le jeu complet, payées une seule fois.

**ADR-024 · Une couche LLM : un fournisseur auto-hébergé compatible OpenAI, le cloud derrière pseudonymisation, le
rejeu, pas de LlamaIndex.**
« Local » désigne n'importe quel serveur compatible OpenAI que nous hébergeons : un Mac mini injoignable devient une
panne de serveur ordinaire (délai de 3 s, contrôle de santé, bascule vers le rejeu). Le cloud exige un composant de
pseudonymisation, imposé par le code. *Écartés :* une classe par outil local (même API) ; LlamaIndex (doublon de
LangChain/LangGraph pour quelques centaines de documents).

**ADR-030 · L'urgence de l'extraction n'est volontairement pas réglée davantage.**
Chaque désaccord avec les étiquettes du jeu de données est d'un niveau, jamais 1 contre 3 : le modèle penche vers
« 2 ». Régler davantage la grille ajusterait le prompt à notre propre grille plutôt que d'améliorer le produit, et
l'évaluation rapporte l'accord exact et l'accord à un niveau près. *Écarté pour l'instant :* recalibrer la grille sur
les erreurs (surapprentissage). *Note, avec l'ADR-042 :* l'urgence fonde désormais le critère « bloquant » du tri des
bugs, et le penchant se voit en direct : les signalements Android d'un compte plafonnent à 2 là où les étiquettes
disent 3, d'où 5 comptes bloqués au lieu de 6. Le critère n'en demande que 2, donc aucun niveau ne change ; l'urgence
reste non réglée, et mesurée.

## Les données

**ADR-007 · Postgres et pgvector, pas de base vectorielle séparée.**
Une seule base pour les données, les embeddings et l'état des graphes. Le volume est petit.

**ADR-009 · Un jeu de données construit avec des signaux plantés.**
Aucune donnée n'est fournie ; les signaux plantés font du jeu de démo un jeu d'évaluation.
Voir [le jeu de données](/fr/foundations/dataset/).

**ADR-014 · Une recherche ciblée sur Postgres.**
Quatre usages précis (recherche dans les retours, rapprochement avec le backlog, contexte stratégique, exemples pour
l'estimation), chacun mesuré. *Écartés :* LlamaIndex, une base vectorielle dédiée, GraphRAG (disproportionnés).

**ADR-022 · Horloge de démo et thèmes stables.** *(Mise en œuvre par l'ADR-041.)*
Une date « maintenant » figée pilote tous les calculs relatifs au temps ; les thèmes ont une identité stable et les
nouveaux retours rejoignent les thèmes existants. Sans cela, une injection en direct rebat les thèmes et le
classement, et le pic planté s'estompe entre la préparation et le jour de la démo.

**ADR-041 · Un nouveau retour rejoint un thème par la règle même du regroupement ; tendances calculées à la lecture.**
Avant que le reste soit regroupé, un nouveau retour rejoint un thème existant quand il est, en moyenne, à moins de la
distance du regroupement lui-même (0,41) des membres du thème. Les nouveaux retours sont d'abord regroupés entre
eux : un groupe d'au moins 4 rejoint un thème en entier ou devient un nouveau thème en entier. Le nom d'un thème ne
change jamais. Les tendances comparent les 14 derniers jours aux 14 d'avant, sur l'horloge de démo, calculées à la
lecture des thèmes et jamais enregistrées ; un thème est en hausse avec au moins 8 retours récents et plus de
+50 %. Mesuré sur les données réelles : 4 retours rattachés, tous les 4 au bon thème, 0 erreur, aucun appel au
modèle ; l'export PDF du Gantt est le seul thème en hausse pour chaque date de démo du 2 au 6 décembre. *Écartés :*
un second seuil de similarité (un nombre de plus à expliquer), des fenêtres d'une semaine (elles manquent le pic
planté), un minimum de 5 (de petits thèmes montent par hasard), des tendances enregistrées par le graphe (périmées dès
que l'horloge ou les données bougent). Voir [Comprendre les retours](/fr/product/understand/).

## L'environnement simulé

**ADR-005 · Plane comme outil de gestion de projet de Cadenza.**
Un vrai outil open source avec API, file *Intake* et webhooks : les stories atterrissent dans un vrai backlog. Il
garde sa propre base Postgres 15. *Compromis :* Plane est lourd en mémoire, et son API a changé de vocabulaire
récemment (« issues » devenues « work items ») : toutes les adresses sont regroupées en un seul endroit.

**ADR-006 · Mailpit pour le canal e-mail.** *(La partie stockage est remplacée, voir ADR-023.)*
Un vrai protocole (SMTP), aucun compte externe ; passer à une vraie messagerie ne change que le connecteur.

**ADR-010 · Une seule stack docker, sans profils.**
Une commande démarre le produit et toute l'entreprise simulée. La séparation produit / simulation est conceptuelle,
pas technique.

**ADR-011 · Prefect pour l'automatisation.** *(Périmètre réduit : horizon « Full ».)*
Prefect décide *quand* (planification, reprises), LangGraph décide *comment* l'agent raisonne. L'injection en direct
pendant la démo passe par un simple point d'API.

**ADR-012 · BookStack comme wiki produit.** *(Horizon « Full ».)*
Une API REST solide, une installation légère ; il donne à l'agent le contexte stratégique (OKR, personas) pour juger
l'impact.

**ADR-013 · Traefik comme seul point d'entrée.**
Des adresses lisibles en `*.localhost`, pas de jonglage de ports, interface et API sur la même origine.

## Le stockage

**ADR-018 · Cloudflare R2 pour le stockage objet.** *(Remplacée le jour même par l'ADR-023 ; R2 reste une option de
configuration.)*
Un S3 géré, sans conteneur. *Compromis à l'époque :* les retours bruts dans un compartiment cloud.

**ADR-023 · S3 auto-hébergé avec silo, partagé par Plane et PO Copilot.**
Pas de dépendance réseau pour le stockage pendant la démo, pas d'identifiants cloud, les envois de fichiers de Plane
fonctionnent, et « les données clients restent dans votre infrastructure » redevient vrai. Passer sur R2 est une
adresse et des clés. *À revoir si* la démo doit tourner sans la stack, ou si un stockage géré est souhaité.

## La confiance et la démo

**ADR-040 · Un message de l'équipe Cadenza qui nomme un seul compte client lui est rattaché, marqué comme relayé.**
Un commercial écrit depuis le domaine de Cadenza, qui n'est celui d'aucun compte. Le code cherche dans le texte le nom
complet des comptes, dans la liste fermée : s'il en trouve exactement un, le message lui est rattaché ; aucun ou
plusieurs, il reste non rattaché, jamais deviné. Chaque message de l'équipe est marqué comme tel, et cette marque
plafonne la confiance d'une demande appuyée par un seul compte ou par l'équipe seule. *Écarté :* demander au modèle de
quel client parle un message (le code peut trancher sur une liste fermée). *Compromis :* un nom court ou une
abréviation ne rattache rien. Voir [Confiance et sécurité](/fr/product/trust/).

**ADR-015 · Un serveur MCP qui expose PO Copilot.** *(Horizon « Full ».)*
Il réutilise la même couche de services, rend l'agent utilisable depuis n'importe quel client MCP et garde la
validation humaine (il ne fait que proposer). *Écarté :* un serveur MCP par outil interne.

**ADR-016 · Une couche de confiance.**
Pseudonymisation vers le cloud, garde contre l'injection de prompt, détection des pressions, traitement honnête des
signaux faibles. Les retours clients sont des entrées non fiables et des données personnelles. Voir
[Confiance et sécurité](/fr/product/trust/).

**ADR-017 · Une démo déterministe.**
Un état de référence restaurable en une commande, une simulation figée, le mode rejeu et une vidéo de secours : la
démo ne doit pas dépendre de la chance.

**ADR-021 · Ce site : Astro Starlight, servi par Cloudflare.**
Une navigation et une recherche à la GitBook dans un site statique, déployé à chaque push par l'intégration Git de
Cloudflare. Un contrôle automatique bloque secrets, adresses privées et vraies adresses e-mail. *Écarté :* GitBook en
SaaS (hébergé hors de Cloudflare). *Amendement :* un Worker qui sert des fichiers statiques plutôt qu'un projet Pages
(la voie actuelle de Cloudflare pour les sites statiques), protégé par Cloudflare Access dès le départ ; la
construction échoue si le contrôle trouve un problème. Voir [Ce site](/fr/this-site/).

**ADR-036 · Un site bilingue, l'anglais fait foi.**
Le site existe en anglais et en français, avec un sélecteur de langue ; l'anglais est à la racine et sert de
référence, le français en est la traduction, sous `/fr/` (décidé le même jour : d'abord le français, puis l'anglais,
puisqu'il s'agit d'une documentation technique). Les extraits réels du produit (prompts, sorties du modèle, citations de clients)
restent en français dans la version anglaise, avec une courte glose. *Écarté :* une traduction automatique à la
construction (du texte non relu sur un site public). *Compromis :* chaque changement s'écrit deux fois.
