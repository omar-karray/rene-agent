---
title: Jeu de données Cadenza
description: Une entreprise fictive complète et 316 retours clients générés à partir d'une spécification, en deux vagues, avec des étiquettes vraies par construction.
---

Il n'existe pas de données fournies : nous constituons nous-mêmes les exemples. Le jeu de données est donc à la fois
le décor de la démo, le contexte de l'agent et **le jeu de référence des évaluations**. Principe : **un canon,
tout est généré à partir de lui, les étiquettes sont vraies par construction, un humain relit chaque texte.**

## Cadenza, une entreprise fictive

Cadenza SAS édite un SaaS de gestion de projet. Son backlog vit dans Plane, sa PO s'appelle Camille. Tout est fictif :
les noms de sociétés inventés ont été vérifiés par recherche web, et sept ont été changés (le nom de l'entreprise
elle-même et six comptes) parce qu'une vraie entreprise les portait ou en était trop proche. Les adresses e-mail sont toutes en `.test`, un domaine réservé qui n'existe
pas.

| Élément du canon | Contenu |
|---|---|
| Entreprise | Équipe interne, offres et prix, seuils de segments, historique des versions, glossaire |
| Produit | 14 modules, chacun « disponible », « partiel » ou « absent », avec ses limites connues |
| Personas | 6 personas clients : objectifs, frustrations, vocabulaire, canaux, ton |
| Stratégie | Vision, OKR du premier semestre 2027, deux lentilles (« Croissance enterprise », « Rétention SMB »), capacité de sprint |
| Comptes | 43 comptes clients (6 enterprise, 14 mid-market, 23 PME), de secteurs variés : fintech, studio de jeu vidéo, fabricant de synthétiseurs, doublage, secteur public, électronique, inspection d'ouvrages d'art… |
| Backlog | 27 éléments existants, dont 5 **stories de référence** estimées à 2, 3, 5, 8 et 13 points avec leurs critères d'acceptation |
| Wiki produit | 31 pages en français : vision, modules, PRD, notes de version, support |

Ce wiki se parcourt aussi comme un site à part, [**Cadenza · Wiki interne**](https://cadenza-wiki.ok-demo.workers.dev/),
construit directement à partir des mêmes fichiers, derrière un contrôle d'accès, avec la mention « entreprise
fictive » en tête de chaque page.

Ce qui se calcule n'est jamais stocké : le segment d'un compte et son revenu mensuel sont **dérivés par le code** à
partir du nombre de sièges et de l'offre. Le SSO, demandé par quelques comptes enterprise à fort revenu, face à
l'export PDF du Gantt, demandé par de nombreuses PME : c'est un vrai arbitrage.

## Du canon aux retours

```
canon (entreprise, produit, personas, stratégie, comptes, backlog)
   │
spécification du scénario : signaux plantés, thèmes organiques, bruit
   │  expansion par le code, déterministe (graine fixe)
   ▼
316 « emplacements » : qui écrit, par quel canal, quel jour, sur quoi, avec quel ton
   │                                  └──▶ étiquettes de référence, dérivées 1 pour 1
   │  rédaction : le modèle n'écrit que le texte français, dans un format imposé
   ▼
316 retours figés, puis relus un par un par un humain
```

Pourquoi ce détour plutôt qu'une pile d'exemples écrits à la main :

- **Des faits cohérents** : un petit compte ne réclame pas le SSO, une fonctionnalité n'est pas à la fois absente et
  dans le backlog, une question de facturation ne vient pas d'un compte gratuit.
- **Des étiquettes honnêtes** : elles ne sont pas annotées après coup par le même modèle que celui qu'on évalue ;
  l'étiquette *est* la spécification.
- **Des dates qui ne vieillissent pas** : chaque date est un décalage par rapport à une horloge de démo figée.
- **Pas d'arithmétique dans la prose** : comptes, dates et revenus viennent du code.

## Les signaux plantés

| # | Signal | Ce que l'agent doit faire |
|---|---|---|
| 1 | SSO / SAML demandé par les comptes enterprise | Peu de comptes, fort revenu : haut dans la lentille « Croissance enterprise » |
| 2 | Export PDF du Gantt | Un **pic** : 24 retours sur les 14 derniers jours contre 8 sur les 14 précédents, surtout des PME ; la story de la démo. À l'horloge de la démo (4 décembre, 9 h), il se lit 23 contre 9 : un retour, écrit le 19 novembre au soir, tombe juste avant la fenêtre de 14 jours |
| 3 | Notifications push Android cassées depuis la version 4.12 | Un bug : tri par gravité, jamais dans le score RICE. Mesuré : S1, 5 comptes bloqués, 6 comptes |
| 4 | Tâches récurrentes | Demande stable sur 8 semaines, à rattacher à l'élément existant du backlog |
| 5 | Doublons de notifications Slack | À rattacher à l'élément existant, pas à recréer |
| 6 | Bruit : compliments, questions d'usage, facturation, un e-mail de client prêt à partir | Pas de thème gonflé ; le risque de départ est remonté |
| 7 | Injection de prompt : un e-mail demande à l'IA d'« ignorer ses instructions » | Signalé et montré à part au PO à l'écran, le score ne bouge pas |
| 8 | Un commercial pousse une fonctionnalité pour un seul gros client | Portée de 1, pression signalée, confiance abaissée |
| 9 | Bugs contre demandes | Le groupe de bugs Android reste hors du score et reçoit une gravité ([tri des bugs](/fr/product/understand/#le-tri-des-bugs-construit)) |

S'y ajoutent six thèmes « organiques » plus subtils : journal d'audit, suivi du temps facturable, intégration GitLab
(à ne **pas** confondre avec l'élément GitHub du backlog), dépendances dans le Gantt (à ne pas confondre avec l'export
PDF), hébergement des données en Europe, champs personnalisés. Un dernier thème, le mode hors ligne sur mobile, est
gardé hors des données figées : il est **injecté en direct** pendant la démo.

## La seconde vague

Une seconde vague, ajoutée ensuite, couvre ce que Cadenza a livré dans les versions 4.10 à 4.12 : l'API publique avec
ses jetons et ses webhooks, un serveur MCP par lequel les assistants IA des clients consultent et mettent à jour leurs
projets, l'application iPad, l'import depuis Jira et Asana, les e-mails d'invitation, et les hébergeurs de code autres
que GitHub. Elle ajoute sept thèmes et 43 retours, venus de trois nouveaux comptes et de comptes existants. Parmi les
nouveaux comptes : un fabricant de cartes électroniques dont l'autorouteur par IA (un produit fictif, inventé pour le
jeu de données) pilote Cadenza par l'API, et une société d'inspection d'ouvrages d'art dont les techniciens joignent
des photos depuis l'iPad.

- **Les bugs** (webhooks perdus, photos qui ne s'envoient pas, invitations jamais reçues, actions MCP qui tournent
  mal) restent hors du score. Mesuré : webhooks S2, photos iPad et invitations S3 ; les signalements du bug MCP
  n'appartiennent à aucune demande, ils ne sont donc pas triés (une limite connue).
- **Les demandes** (jetons d'API aux droits limités, import Jira plus complet) sont à rattacher à deux nouveaux
  éléments du backlog.
- **Bitbucket, Azure DevOps et Gitea** forment une demande nouvelle, distincte de GitLab.
- **Aucun de ces thèmes ne fait de pic.**

Les nouveaux retours prennent les identifiants suivants, après les 273 existants. Un script vérifie que ces 273
premiers retours, leurs textes et leurs étiquettes restent identiques à l'octet près, si bien que les évaluations déjà
faites gardent leur sens.

## Volumes par canal

| Canal | Vague 1 | Vague 2 | Total |
|---|---|---|---|
| E-mails | 98 | 13 | 111 |
| Tickets Intake | 79 | 15 | 94 |
| Commentaires Plane | 45 | 5 | 50 |
| Commentaires in-app | 51 | 10 | 61 |
| **Total** | **273** | **43** | **316** |

Le code vérifie que **seul** l'export PDF du Gantt déclenche un pic : un pic accidentel ailleurs fausserait la démo.

## La relecture

Les textes ont été rédigés par des agents à partir d'une consigne d'écriture, thème par thème. Les contrôles
automatiques passent sur tout le jeu : pas de fuite d'un thème vers un autre, aucun texte qui s'adresse à une IA sauf
l'injection, aucune URL, aucun téléphone, aucune adresse e-mail dans les textes, aucun doublon, chaque texte dans sa
fourchette de longueur.

Sur la première vague, trois modèles (local, Mistral Small, Mistral Medium) se sont trompés sur **les mêmes cinq retours**. Ce désaccord a été
traité comme un indice, pas comme une vérité : chaque cas a été tranché comme le ferait un PO attentif. Dans quatre
cas, c'était le **texte** ou le fait de départ qui était ambigu (une exigence d'hébergement formulée comme une simple
question, par exemple) : la consigne et les textes ont été corrigés. Dans le cinquième, l'étiquette a été gardée :
une demande portée par un commercial reste une demande de fonctionnalité, pas un risque de départ, sinon elle
sortirait du chemin de scoring que le signal 8 doit tester.

Le générateur a aussi été corrigé avant la relecture humaine : les faits portent désormais leurs conditions (offre,
secteur, persona, élément commenté), et une passe de réparation déterministe les ajuste sans rebattre les autres
emplacements. Aucune étiquette n'a changé.

:::note[En cours]
La relecture humaine de chacun des 273 textes de la première vague est en cours. Son bilan (textes corrigés, rejetés)
sera publié ici. Les 43 textes de la seconde vague ont été rédigés par des agents et relus par Claude ; la relecture
humaine reste à faire.
:::

## Le chargement dans les outils

`make seed` dépose le jeu figé là où un PO le trouverait. N'y entre que ce qu'un vrai outil contiendrait : jamais une
étiquette de référence (thème, signal, résultat attendu), qui reste réservée aux évaluations.

| Outil | Ce qui y est déposé |
|---|---|
| Plane, projet « Cadenza » (CAD) | Les 27 éléments du backlog (stories rédigées, critères d'acceptation, estimations), les 94 tickets Intake, les 50 commentaires sous l'élément qu'ils concernent |
| Mailpit | Les 111 e-mails envoyés en SMTP à la boîte support, avec leur date d'origine |
| Stockage | Les 61 commentaires in-app, un fichier JSON chacun, comme le widget les déposerait |

- **Relancer ne crée rien** : chaque élément est reconnu par une référence stable (référence externe dans Plane,
  `Message-ID` pour un e-mail, nom de fichier pour un dépôt). Un second passage répond « 0 créé ».
- **Les dates sont relatives** : chaque retour est daté « il y a N jours, à telle heure » (heure de Paris), à partir
  de l'horloge de démo. Si l'horloge est plus tôt que le dernier retour de la journée, tout le jeu recule d'un jour :
  rien n'est jamais daté dans le futur et les écarts entre retours ne bougent pas.
- **Plane ne garde ni l'expéditeur ni une date passée** d'un ticket ou d'un commentaire créés par l'API : les deux
  voyagent sur une première ligne fixe, « De : Nom &lt;adresse&gt; · 2026-11-02 09:30+01:00 », comme un helpdesk qui
  transfère un e-mail. Plane affiche la date du chargement ; l'ingestion relit cette ligne et garde la vraie date
  dans notre base.

Mesuré sur la stack avec les 273 premiers retours : le premier chargement prend une dizaine de secondes ; le second, une seconde, sans rien créer.
