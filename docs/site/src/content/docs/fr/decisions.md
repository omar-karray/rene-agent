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
*Compromis :* moins de souplesse. *Mesuré (2026-12-04, une anecdote, pas une statistique : 3 passages sur 10 retours
fixes) :* un agent libre avec trois outils de lecture a répondu en 2 appels au modèle et environ 40 s, les 10 retours
valides, aucun identifiant inventé, l'injection signalée et pas suivie, à chaque passage ; mais à chaque passage, 3
de ses 5 scores RICE contredisaient ses propres facteurs, et sa réponse arrivait enveloppée dans un bloc Markdown
plutôt que sous forme de données. Le workflow traite les mêmes 10 retours en 10 appels et 25 s, l'arithmétique dans
le code. L'échec observé est celui pour lequel existe l'ADR-003
([la référence](/fr/foundations/evaluations/#un-agent-libre-mesuré--la-référence)).

**ADR-003 · Le LLM lit, le code calcule.**
RICE, portée, confiance et tendances sont du Python pur : reproductibles, explicables, testés. Le modèle ne fait que
les jugements (impact, formulation), avec une grille et des citations.

**ADR-008 · Validation humaine avant toute écriture dans le backlog.**
Le PO reste le décideur ; l'agent propose et justifie.

**ADR-031 · Les valeurs du calcul des scores, confirmées par le responsable du projet.**
Les valeurs que le code de calcul lit dans le fichier de stratégie. MoSCoW par part cumulée de la capacité du sprint
(la règle DSDM) : Must ≤ 60 %, Must + Should ≤ 80 %, les trois ≤ 100 %, le reste Won't. L'effort en points de story
à partir d'une taille de T-shirt : XS 1, S 2, M 5, L 8, XL 13. L'Impact sur l'échelle RICE classique 0,25 / 0,5 / 1 /
2 / 3, chaque niveau décrit au regard des objectifs du semestre. La confiance à partir de trois contrôles comptables
(au moins 5 retours, au moins 2 canaux, 70 % d'accord sur la polarité) : les trois → 100 %, deux → 80 %, moins →
50 %. Une proposition MoSCoW, du modèle ou du PO, est un plafond : le code peut l'abaisser quand le budget est
épuisé, jamais l'élever. *Écarté :* WSJF ou valeur/effort seuls (gardés comme seconde vue) ; une confiance donnée
par le modèle (ni comptable, ni explicable). *À revoir si* la vraie règle de capacité diffère, ou si un relecteur
attend un autre cadre.

**ADR-034 · Les étapes du modèle dans la priorisation : un élément à la fois, des preuves choisies par le code, des chiffres contrôlés.**
Le graphe de priorisation alterne code et modèle. Le code choisit les preuves ; un appel par demande donne un niveau
d'Impact selon la grille de la stratégie, avec des citations, et un effort en taille de T-shirt ancré sur des stories
de référence ; le code calcule le score ; un appel par élément propose une catégorie MoSCoW à partir des faits du
code, sans texte client ; le code applique la règle de capacité ; un appel par élément explique le score, y compris
les seuils, calculés par le code, qui le feraient passer devant l'élément du dessus. Le modèle voit au plus 8
preuves, une par compte à tour de rôle. À la seule nouvelle tentative, le code refuse une citation hors de ce qui a
été montré et tout chiffre absent de l'entrée du modèle. Un élément signalé n'est montré à aucun appel, et une
proposition ne peut qu'abaisser une catégorie : testé avec un modèle factice qui obéit aux injections. *Écarté :* un
seul appel MoSCoW pour tout l'ensemble (le modèle comparerait et trierait, et le texte d'un élément influencerait la
catégorie d'un autre) ; les identifiants bruts des retours comme citations (plus faciles à inventer) ; une
explication qui calcule elle-même « ce qui changerait » (de l'arithmétique dans un prompt). *Compromis :* les nombres
écrits en lettres échappent au contrôle ; l'effort en T-shirt est le facteur le plus fragile. Premier classement
réel : 30 appels valides sur 30, 103 s.

**ADR-035 · La capacité MoSCoW : les Must d'abord.**
Une décision du responsable du projet, sur le premier classement réel. Appliquée dans l'ordre RICE, la règle de
capacité laissait trois Could classés au-dessus du SSO prendre 33 des 40 points, et le SSO, proposé Must (13 points),
finissait Won't. DSDM engage les Must d'abord : le code place désormais les éléments par plafond (les Must proposés,
puis les Should, puis les Could), dans l'ordre du classement à l'intérieur d'un plafond, chacun dans la catégorie la
plus haute, depuis son plafond, qui tient encore ; les décisions restent affichées dans l'ordre du classement.
*Écarté :* une passe par catégorie (un Must plus petit et moins bien classé prenait le budget et repoussait en Won't
un Must plus gros et mieux classé, attrapé par un test existant) ; garder l'ordre du classement (un « bon à avoir »
ne passe jamais devant un « indispensable » pour la capacité). Le code du calcul des scores reste à 100 % de
couverture des lignes et des branches.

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

**ADR-047 · Les lentilles stratégiques expliquent, elles ne déforment pas ; les nouvelles et le digest sont écrits par le code.**
Décisions du propriétaire. Une lentille change une seule chose, le poids de chaque segment dans la portée, lu dans le
fichier de stratégie avec les objectifs qu'elle sert ; l'écran de priorisation montre ces poids et ces résultats
clés à côté du classement (`GET /strategy`), et la page des lentilles du wiki donne les mêmes chiffres. Aucune
lentille ne touche à Impact, Confidence ou Effort, et aucun classement n'est ajusté pour une histoire : sous
« Croissance enterprise », le SSO passe de la 7e à la 6e place, pas plus haut, et l'écran dit pourquoi. « Depuis
votre dernière visite » sur l'accueil (`GET /home/since`) et le digest hebdomadaire (`POST /digest/send`, via
Mailpit, à une adresse fictive en `.test`) sont calculés et écrits par le code à partir des mêmes nouvelles :
nombres, thèmes en hausse, bugs S1/S2, derniers passages de l'agent ; aucun appel au modèle, aucun texte client dans
l'e-mail, chaque valeur échappée. Pas de chiffre de temps gagné : nous ne savons pas le mesurer. *Écarté :* un digest
écrit par le modèle (rien n'y demande de jugement, et le code ne peut pas inventer un chiffre). *À revoir si* le PO
veut recevoir le digest selon un calendrier. Voir [Arbitrer les priorités](/fr/product/prioritize/) et la
[vue d'ensemble du produit](/fr/product/overview/).

**ADR-038 · Une seule pause pour le PO, et l'identifiant externe de Plane contre les doublons.**
Le graphe des stories s'arrête une fois, sur la story rédigée ; le PO la valide (modifiée ou non), la rejette ou en
demande une autre. Le work item créé dans Plane porte un identifiant externe propre à la story : l'agent le cherche
avant de créer, et Plane refuse un doublon. Une reprise après une panne retrouve donc le work item au lieu d'en créer un
second. Le PO modifie les mots, jamais la liste des preuves. *Écarté :* se fier seulement à notre propre base (elle ne
voit pas un work item dont la réponse s'est perdue). *Depuis :* la critique INVEST et l'estimation
s'insèrent avant la pause, comme prévu (ADR-044) ; la pause elle-même ne change pas.

**ADR-044 · Un critique INVEST, une boucle de révision, et une estimation relative tenue à ses comparaisons.**
Entre le brouillon et la relecture du PO, le graphe des stories ajoute `invest_critic ⇄ revise` (deux révisions au
plus, après quoi la story part en relecture telle quelle, son verdict affiché) et `estimate`. Le critique donne à
chaque lettre d'INVEST `ok`, `fragile` ou `ko` avec une raison ; le code décide qu'une story passe (aucun `ko`) et où
elle va. L'estimation est relative : le modèle compare la story à chaque story de référence du canon (cinq stories
livrées à 2, 3, 5, 8 et 13 points, rangées par similarité calculée sur notre machine), donne pour chaque référence
une raison puis « plus petite », « comparable » ou « plus grosse », puis des points de Fibonacci. Le code refuse, au
seul nouvel essai, une référence manquante, répétée ou inconnue, un chiffre que le modèle n'a pas lu, et une
relation qui contredit les points. L'échelle arrondit : « plus grosse » demande au moins les points de la référence,
« plus petite » au plus, « comparable » un cran d'écart au plus. Au-delà de 13 points, le code demande 2 ou 3
sous-stories. Une étape qui échoue après le nouvel essai garde pourquoi, et la story arrive quand même au PO. Les
points d'une story validée remplacent l'Effort en taille T-shirt dans RICE. *Mesuré* (local) : critique, 6 lettres
cassées sur 6 repérées, un faux `ko` sur 5 bonnes stories ; estimation, en leave-one-out, 15 réponses sur 15, 9
exactes, 12 à un cran près, stables sur 3 tours. *Pourquoi l'arrondi :* avec un « plus grosse » sans sujet, le
modèle décrivait parfois la référence, pas la story ; nommer le sujet l'a réglé, mais un ordre strict ne laissait
aucune valeur à une story entre deux références voisines (8 et 13), et un brouillon réel a été refusé deux fois ;
une règle dans le prompt pour ce cas a rendu le modèle moins bon (6 refus sur 15). *Écarté :* faire calculer les
points par le code à partir des relations (l'intervalle entre voisines est vide ou ambigu ; le nombre du modèle est
le jugement) ; des estimations absolues en jours (des points n'ont de sens que par rapport au travail que l'équipe a
dimensionné). *À revoir si* le leave-one-out passe sous 10 sur 15 à un cran près, ou si le PO corrige la plupart des
estimations. Voir [Formaliser](/fr/product/formalize/).

**ADR-045 · L'assistant de conversation : une boucle écrite à la main, des outils natifs, une réponse séparée et vérifiée, des tours suivis en SSE.**
Feu vert du propriétaire sur le plan, après une relecture indépendante (6 défauts corrigés). Le graphe est `prepare →
agent ⇄ tools → answer`, écrit à la main plutôt qu'avec l'agent tout fait de LangGraph (déprécié ; son successeur
demande un paquet que nous n'avons pas). L'agent appelle les outils nativement ; son propre texte n'est jamais montré ;
si son premier essai d'un tour n'appelle aucun outil, le code le lui rappelle une fois. La réponse est un appel
structuré à part, affiché au fil de l'écriture, que le code vérifie : chaque référence typée et rendue par un outil,
chaque chiffre (y compris dans le libellé d'un lien) présent dans les données des outils, la question ou les notes de
l'écran ; un nouvel essai avec la raison, puis une réponse de secours écrite par le code : aucun chiffre invérifiable
n'arrive au PO. Six outils, en lecture seule sauf `draft_story`, qui lance le graphe des stories et s'arrête à sa
pause ; il n'y a pas d'outil Plane. Un brouillon ne démarre que sur la demande explicite du PO, pour une demande qu'il
a nommée, sélectionnée ou vue avant tout texte client dans ce tour, ce qui ferme le chemin d'injection. Chaque tour
tourne en arrière-plan, suivi en SSE avec un numéro de séquence par conversation : il survit à un changement de
page, à un rechargement et à une reconnexion ; Arrêter peut se répéter ; un second message pendant un tour reçoit
409. *Compromis :* la vue en direct est en mémoire (un redémarrage de l'API met fin à un tour en cours ; la
conversation enregistrée survit), la recherche se fait au cosinus seulement, une conversation par navigateur, 10 à
20 s avant le premier fragment sur le modèle local. *Écarté :* l'agent tout fait (plus haut) ; des réponses en texte
libre (rien que le code puisse vérifier). *À revoir si* le taux de réponses de secours dépasse une sur cinq, ou si un
fournisseur cloud est débloqué. Voir [L'assistant](/fr/product/assistant/).

**ADR-033 · LangGraph Studio tourne en local sur les vrais graphes, sans traçage.**
Une commande de développement lance le serveur de développement de LangGraph dans le conteneur de l'API, traçage et
statistiques d'usage coupés, joignable seulement depuis la machine elle-même. Un passage Studio utilise les mêmes
graphes compilés que les passages en ligne de commande, reliés aux vraies dépendances, avec l'enregistreur d'étapes
et le journal des appels au modèle, et écrit sa propre ligne de passage. Les paquets de Studio sont installés à la
demande dans le conteneur qui tourne, pas intégrés à l'image. *Écarté :* une copie des graphes pour Studio (deux
chemins de code) ; les paquets dans l'image (+151 Mo) ; le traçage cloud LangSmith (pas de données personnelles
brutes vers un service cloud). *Compromis :* une réinstallation après chaque reconstruction ; le changement de
modèle à chaud n'atteint pas le processus de Studio.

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

**ADR-026 · Le bac à sable de la console : le seul appel au modèle en texte libre.**
Une décision du responsable du projet. La console de développement a un bac à sable pour parler au modèle actif
pendant la construction. C'est le seul appel sans sortie structurée, acceptable parce qu'une personne lit la réponse
et qu'aucun code ne l'analyse. Il passe par la même couche LLM, la même file d'une requête à la fois et le même chemin
de pseudonymisation ; le rejeu et un fournisseur cloud verrouillé sont refusés avant le moindre jeton ; les
conversations sont bornées. Les écrans produit ne s'en servent jamais. Également décidé : une première version de
l'assistant conversationnel arrive juste après la première porte, avec les outils qui existent alors, pour essayer
l'agent au fil de la construction. *Compromis :* une exception à la règle de sortie structurée, limitée à un outil
dont aucun code ne lit la réponse.

**ADR-029 · Le prompt d'extraction connaît le produit : le catalogue des modules, généré par le code.**
Une décision du responsable du projet. La version 3 du prompt d'extraction contient « ce que Cadenza fait
aujourd'hui » : une ligne par module du catalogue produit, avec ses fonctions, construite par le code et placée une
fois dans le message système (le texte client n'y va jamais). Les limites connues et les modules absents sont
laissés de côté : la liste répond à « est-ce que ça existe ? », le backlog à « qu'est-ce qui manque ? ». Mesuré sur
les 273 retours, même modèle, version 2 → 3 : type correct 96,3 % → 97,8 %, questions lues comme des demandes 6 → 2,
aucune nouvelle erreur, urgence exacte 72,2 % → 76,1 %. *Coût :* latence médiane par appel 2,0 s → 2,4 s, polarité
du sentiment 77,3 % → 75,7 %, et un retour laissé non traité après deux refus de sa citation. *Écarté :* une liste
écrite à la main dans le prompt (deux sources qui divergent) ; retrouver les pages produit utiles pour chaque texte
(plus tard). *À revoir si* le catalogue dépasse quelques dizaines de lignes. Voir
[Évaluations](/fr/foundations/evaluations/).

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

**ADR-027 · La collecte rattache un retour à un compte par le domaine de l'e-mail de l'expéditeur.** *(Modifiée par l'ADR-040.)*
Une décision du responsable du projet. Un auteur appartient au compte dont le domaine est celui de son adresse ;
l'identifiant de compte propre au widget dans l'application l'emporte quand il est connu. Seul un domaine détenu par
un compte correspond : un expéditeur de messagerie gratuite ou un employé de Cadenza reste non rattaché plutôt que
deviné (l'ADR-040 rattache plus tard un message de l'équipe qui nomme exactement un compte). Un nouveau collègue
d'un client est reconnu sans liste de contacts à tenir. *Écarté :* une liste de contacts par compte (une liste de
plus à synchroniser, qui rate les nouveaux collègues) ; demander au modèle quel client a écrit un texte (une
devinette là où le code peut trancher). *À revoir si* deux comptes partagent un domaine, ou si un client écrit depuis
une messagerie publique.

**ADR-028 · La déduplication à la collecte : même auteur, mêmes mots, le plus ancien gardé.**
Une décision du responsable du projet. Une empreinte de l'adresse de l'expéditeur et du texte normalisé (casse et
espaces ; l'objet laissé de côté). Un second retour avec la même empreinte, dans le même passage ou déjà enregistré,
tous canaux confondus, est sauté ; le plus ancien est gardé. La portée compte des retours et des comptes : un agent
du support qui transfère l'e-mail d'un client dans Plane ne doit pas compter deux fois. L'auteur fait partie de
l'empreinte : deux clients qui postent le même « +1 » comptent tous les deux. *Écarté :* une déduplication par
similarité (des textes presque identiques de personnes différentes sont des preuves, et la similarité relève du
regroupement en thèmes) ; pas de déduplication (une portée gonflée). *À revoir si* de vrais transferts changent les
mots (réponses citées, signatures) et passent au travers.

**ADR-032 · Les thèmes : un regroupement par lien moyen sur des vecteurs texte et besoin, nommés par le modèle.**
Le vecteur d'un retour combine deux embeddings calculés dans le processus : son texte complet, et son besoin (les
demandes trouvées par l'extraction, sinon sa citation clé). Seuls les demandes, les bugs et les retours
d'ergonomie sont regroupés. Le regroupement hiérarchique par lien moyen sur la distance cosinus (déterministe,
indépendant de l'ordre) s'arrête à 0,41 ; les groupes de moins de 4 retours restent dans le reliquat. Le modèle ne
fait que nommer un groupe, à partir d'au plus 8 membres proches de son centre, jamais un retour signalé, sans aucun
chiffre. Mesuré sur les 273 retours, sur 11 thèmes : texte seul 6, citation clé 5, besoin seul 6, citation + besoin
8, texte + citation 7, texte + besoin 11. En réel, sur le modèle local : 11 thèmes, les 5 signaux plantés et les 6
thèmes organiques, aucun bruit dans un thème. *Écarté :* HDBSCAN (une bibliothèque et deux paramètres de densité pour
quelques centaines de retours) ; le lien de Ward ou le lien complet (mesurés, jamais meilleurs) ; k-means (il faut
connaître le nombre de thèmes à l'avance) ; laisser le modèle regrouper les retours (pas reproductible).
*Compromis :* le seuil est réglé sur le jeu de données sur lequel il est noté.

**ADR-037 · Les demandes : une par thème ou par besoin restant ; rapprochement avec le backlog par une présélection du code et un modèle juge.**
Une demande par thème, appuyée par tous ses membres (un bug quand les bugs sont une majorité stricte, mis de côté
pour le tri), ou une par groupe de retours restants qui expriment un besoin, pour qu'une voix isolée, comme l'e-mail
commercial sur Teams, apparaisse. Rapprochement : le code présélectionne les 3 work items de Plane les plus proches
de la demande, au-dessus d'un cosinus de 0,60 (aucun : nouvelle demande, pas d'appel) ; le modèle juge « même
besoin : lequel, ou aucun », et le code refuse une réponse qu'il n'a pas proposée. Le modèle n'écrit que le titre et
la description. Mesuré : le cosinus seul ne sépare pas les paires qui doivent correspondre de celles qui doivent
rester nouvelles (l'export PDF du Gantt face à l'export PNG déjà livré 0,829, au-dessus des doublons Slack face à
leur propre work item 0,691). En réel : 17 demandes, les 11 demandes de thèmes toutes justes, précision 6/6, rappel
6/10 (les 4 ratés sont des demandes restantes de 1 ou 2 retours que le juge a gardées nouvelles). *Modifiée :* un
retour appuie au plus une demande, imposé par la base (vu quand un e-mail appuyait deux demandes et ajoutait un faux
+1 à la portée). *Écarté :* un seuil de similarité seul (mesuré : aucun ne marche) ; laisser le modèle découper
chaque thème en demandes (pas déterministe). *À revoir si* la précision du juge passe sous 0,8, ou si le backlog
dépasse quelques centaines d'éléments. *Modifiée (rapprochement version 2) :* le code montre
désormais au juge les 5 work items les plus proches au-dessus de 0,60, plus jusqu'à 2 tickets sous lesquels sont
postés les commentaires de la demande, chacun avec un indice compté par le code (« n des m retours de cette demande
sont des commentaires sous ce ticket »), un indice et jamais un rattachement ; le modèle donne à chaque ticket montré
une relation (même besoin, le couvre, partiel, voisin, différent) avec une raison ; le code tranche : l'unique « même
besoin », sinon l'unique « couvre », une égalité ou rien donne une nouvelle demande pour le PO. *Mesuré* (local, nos
propres stories validées exclues du backlog noté) : le bon ticket montré pour 13 demandes sur 13 (10 sur 13 avec les
3 plus proches) ; par demande, précision 1,0 et rappel 8 sur 13 pour les deux versions ; par retour, précision 0,99
et rappel 0,95 ; aucun des 12 commentaires hors sujet entraîné ; 18 appels et 66 s contre 15 et 24 s. Gardée pour la
garantie que le bon ticket est montré et pour une raison par ticket lisible par le PO. *À revoir si* la précision par
demande passe sous 0,8 ou si un indice entraîne un commentaire hors sujet. Voir
[Évaluations](/fr/foundations/evaluations/#le-rapprochement-avec-le-backlog--version-1-contre-version-2).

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

**ADR-046 · Le simulateur remplace les clients, jamais l'agent.**
`POST /simulate/inject` n'écrit que ce que des clients enverraient : des tickets Intake dans Plane et des
commentaires in-app, à partir de textes rédigés à la main, marqués comme simulation et datés de quelques minutes avant
l'horloge de démo ; un test sur un Plane enregistré refuse toute autre écriture. Les écritures de l'agent dans Plane
passent toujours et seulement par la pause d'une story validée. Le bouton et sa boîte de dialogue disent
« Simulation », la route peut être coupée, un second clic n'écrit rien, `make demo-reset` efface tout, et on ne fait
jamais de sauvegarde de référence après une injection. Insights enchaîne injection, collecte et analyse dans un seul
panneau en direct. *En réel :* 12 retours écrits (8 Intake, 4 in-app), collecte +12, un nouveau thème « Mode hors
ligne et synchronisation automatique » en hausse à 12 contre 0, le thème Android intact, 14 appels au modèle, 53 s.
*Écarté :* écrire directement dans notre base (cela sauterait la collecte, la partie que la démo montre). *À revoir
si* un signal a besoin d'un canal que le simulateur n'écrit pas (l'e-mail). Voir
[Comprendre les retours](/fr/product/understand/).

**ADR-012 · BookStack comme wiki produit.** *(Horizon « Full ».)*
Une API REST solide, une installation légère ; il donne à l'agent le contexte stratégique (OKR, personas) pour juger
l'impact.

**ADR-013 · Traefik comme seul point d'entrée.**
Des adresses lisibles en `*.localhost`, pas de jonglage de ports, interface et API sur la même origine.

## Le stockage

**ADR-018 · Cloudflare R2 pour le stockage objet.** *(Remplacée le jour même par l'ADR-023 ; R2 reste une option de
configuration.)*
Un S3 géré, sans conteneur. *Compromis à l'époque :* les retours bruts dans un compartiment cloud.

**ADR-023 · S3 auto-hébergé avec silo, partagé par Plane et René.**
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

**ADR-015 · Un serveur MCP qui expose René.** *(Horizon « Full ».)*
Il réutilise la même couche de services, rend l'agent utilisable depuis n'importe quel client MCP et garde la
validation humaine (il ne fait que proposer). *Écarté :* un serveur MCP par outil interne.

**ADR-016 · Une couche de confiance.**
Pseudonymisation vers le cloud, garde contre l'injection de prompt, détection des pressions, traitement honnête des
signaux faibles. Les retours clients sont des entrées non fiables et des données personnelles. Voir
[Confiance et sécurité](/fr/product/trust/).

**ADR-043 · La première porte est un contrôle de la logique, en local seulement, tant que les fournisseurs cloud et rejeu sont de côté.**
Décision du propriétaire. La règle du projet demande les évaluations sur le modèle local et sur le modèle cloud à
chaque fin de phase ; le propriétaire a mis de côté le fournisseur cloud (ses appels sont refusés tant qu'aucune
offre n'est prise) et le fournisseur de rejeu. La première porte prouve donc la **logique** sur le modèle local
seulement : `make e2e STAGE=prepare|run|check|restore` restaure l'état de référence, vide les tables du pipeline et
retire de Plane nos stories envoyées, puis fait tourner toute la chaîne par l'API (collecte deux fois, analyse deux
fois, priorisation, une story refusée pour un bug, une story rédigée et validée dans Plane), et la juge contre les
étiquettes du jeu de données par identifiant du jeu, jamais par identifiant de base. Les contrôles stricts sont les
invariants du jeu de données (chaque retour tracé une fois, l'injection signalée et lue par aucun score, les 5
thèmes plantés, le pic du Gantt, Android un bug au moins S2, exactement un nouvel élément dans Plane) ; un jugement
du modèle manqué (Slack face à son ticket, l'e-mail Teams) donne « à examiner », pas un échec. Le storyboard, la
répétition et la vidéo de secours passent après une passe sur l'interface. *Écarté :* attendre le fournisseur cloud
(le choix du propriétaire, et la porte de logique n'a besoin d'aucun appel cloud) ; un passage en rejeu (de côté lui
aussi). *À revoir quand* le fournisseur cloud revient : la porte tourne alors sur les deux fournisseurs. Voir
[la première porte](/fr/approach/path/#la-première-porte--en-local-seulement-pour-linstant).

**ADR-017 · Une démo déterministe.**
Un état de référence restaurable en une commande, une simulation figée, le mode rejeu et une vidéo de secours : la
démo ne doit pas dépendre de la chance.

**ADR-021 · Ce site : Astro Starlight, servi par Cloudflare.**
Une navigation et une recherche à la GitBook dans un site statique, déployé à chaque push par l'intégration Git de
Cloudflare. Un contrôle automatique bloque secrets, adresses privées et vraies adresses e-mail. *Écarté :* GitBook en
SaaS (hébergé hors de Cloudflare). *Amendement :* un Worker qui sert des fichiers statiques plutôt qu'un projet Pages
(la voie actuelle de Cloudflare pour les sites statiques), protégé par Cloudflare Access dès le départ ; la
construction échoue si le contrôle trouve un problème. Voir [Ce site](/fr/this-site/).

**ADR-025 · Les écrans produit en français par défaut, en anglais avec un sélecteur ; la console de développement en anglais.**
Une décision du responsable du projet. Les écrans produit sont en français par défaut, avec un sélecteur FR | EN
dans l'en-tête, mémorisé par le navigateur ; pas de langue dans l'URL et pas de framework de traduction : deux
dictionnaires typés, l'anglais vérifié contre le français, si bien qu'une clé manquante fait échouer la vérification
des types. Le jury est français, mais le travail doit pouvoir être lu par un relecteur international. Le contenu
généré reste en français (les clients écrivent en français ; prompts et évaluations sont en français). La console de
développement est en anglais seulement : c'est l'outil du responsable du projet. *Écarté :* une bibliothèque de
traduction avec des routes `/en` (du routage et un middleware pour deux langues et une poignée d'écrans). *À revoir
si* une troisième langue, ou l'indexation des pages produit par les moteurs de recherche, compte.

**ADR-036 · Un site bilingue, l'anglais fait foi.**
Le site existe en anglais et en français, avec un sélecteur de langue ; l'anglais est à la racine et sert de
référence, le français en est la traduction, sous `/fr/` (décidé le même jour : d'abord le français, puis l'anglais,
puisqu'il s'agit d'une documentation technique). Les extraits réels du produit (prompts, sorties du modèle, citations de clients)
restent en français dans la version anglaise, avec une courte glose. *Écarté :* une traduction automatique à la
construction (du texte non relu sur un site public). *Compromis :* chaque changement s'écrit deux fois.

**ADR-048 · Le produit s'appelle René.**
Le sujet demande un « copilote PO » ; pour la démo, le produit reçoit un nom : René, le copilote des Product Owners
de Cadenza. Le nom apparaît partout où une personne le lit (l'interface, l'assistant, les titres de page, ce site, le
texte écrit dans Plane et le récapitulatif hebdomadaire) et n'est écrit qu'une fois par base de code : le changer
tient en une ligne. Les identifiants techniques gardent l'ancien nom (noms des services, adresses locales, le bucket
de stockage, la clé qui marque une story dans Plane) : personne ne les lit, et renommer la clé Plane permettrait
d'envoyer une seconde fois une story déjà envoyée. *Écarté :* un logo ou une mascotte (l'interface reste sobre).
