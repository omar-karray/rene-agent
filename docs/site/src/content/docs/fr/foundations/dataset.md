---
title: Jeu de données Cadenza
description: Une entreprise fictive complète et 486 retours clients générés à partir d'une spécification, en trois vagues, avec des étiquettes vraies par construction.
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
| Produit | 17 modules, chacun « disponible », « partiel » ou « absent », avec ses limites connues |
| Personas | 6 personas clients : objectifs, frustrations, vocabulaire, canaux, ton |
| Stratégie | Vision, OKR du premier semestre 2027, deux lentilles (« Croissance enterprise », « Rétention SMB »), capacité de sprint |
| Comptes | 43 comptes clients (6 enterprise, 14 mid-market, 23 PME), de secteurs variés : fintech, studio de jeu vidéo, fabricant de synthétiseurs, doublage, secteur public, électronique, inspection d'ouvrages d'art… |
| Backlog | 35 éléments existants, dont 5 **stories de référence** estimées à 2, 3, 5, 8 et 13 points avec leurs critères d'acceptation |
| Wiki produit | 36 pages en français : vision, modules, PRD, notes de version, support |

Cadenza a aussi un site public, comme un vrai éditeur de logiciel. À sa racine, une
[**page produit**](https://cadenza-wiki.ok-demo.workers.dev/) d'une seule page, en français (noir, cyan, IBM Plex,
captures du produit dessinées en SVG à partir du canon, pour que ses chiffres ne le contredisent jamais), avec la
mention de fiction en pied de page. Sous `/wiki/`, [**Cadenza · Wiki interne**](https://cadenza-wiki.ok-demo.workers.dev/wiki/),
construit directement à partir des mêmes fichiers que ceux que lit l'agent, avec la mention « entreprise fictive »
en tête de chaque page ; les adresses de ses pages n'ont pas changé quand il est passé sous `/wiki/`. Les deux sont
publics : l'entreprise est fictive, et le dit.

Ce qui se calcule n'est jamais stocké : le segment d'un compte et son revenu mensuel sont **dérivés par le code** à
partir du nombre de sièges et de l'offre. Le SSO, demandé par quelques comptes enterprise à fort revenu, face à
l'export PDF du Gantt, demandé par de nombreuses PME : c'est un vrai arbitrage.

## Du canon aux retours

<figure class="diagram">

```mermaid
flowchart TD
  accTitle: Du canon aux retours
  accDescr: Le canon (entreprise, produit, personas, stratégie, comptes, backlog) et une spécification du scénario (signaux plantés, thèmes organiques, bruit) sont développés par le code, de façon déterministe avec une graine fixe, en 486 emplacements qui disent qui écrit, par quel canal, quel jour, sur quoi et avec quel ton. Les étiquettes de référence en sont dérivées une pour une. Le modèle n'écrit que le texte français, dans un format imposé, ce qui donne 486 retours figés, puis relus un par un par un humain.
  canon[Canon<br/>entreprise, produit,<br/>personas, stratégie,<br/>comptes, backlog]
  spec[Spécification du scénario<br/>signaux plantés, thèmes organiques, bruit]
  slots[486 « emplacements »<br/>qui écrit, par quel canal,<br/>quel jour, sur quoi,<br/>avec quel ton]
  labels[Étiquettes de référence]
  items[486 retours figés]
  review[Relus un par un<br/>par un humain]
  canon --> spec
  spec -- expansion par le code,<br/>déterministe, graine fixe --> slots
  slots -- dérivées 1 pour 1 --> labels
  slots -- le modèle n'écrit que<br/>le texte français,<br/>dans un format imposé --> items
  items --> review
  class canon,spec,items src
  class slots,labels step
  class review po
```

<figcaption>Le code décide qui dit quoi et quand ; le modèle n'écrit que les mots.</figcaption>
</figure>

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

## La troisième vague

Une troisième vague couvre ce que Cadenza a livré en dernier, et ce qu'en disent ses clients : **170 retours**
(FB-0317 à FB-0486) en **29 thèmes prévus**, sur huit sujets, pour un total de **486**. Aucun compte n'a été ajouté.

| Sujet | Thèmes | Retours | Ce qu'écrivent les clients |
|---|---|---|---|
| Assistant Spart AI (bêta) | 6 | 35 | L'assistant IA de Cadenza (fictif), en bêta pour les offres Business et Enterprise : des réponses qui citent des tâches inexistantes, de la lenteur, des réponses en anglais à des questions en français ; des comptes Team qui demandent la bêta, l'activation par projet, le découpage d'une tâche en sous-tâches |
| Serveur MCP | 4 | 25 | Une mise à jour qui efface les champs qu'on ne lui a pas envoyés, une connexion qui échoue quand la double authentification est obligatoire ; plus d'outils de lecture, des outils d'action (commenter, mentionner, chercher) |
| API publique | 4 | 30 | Des filtres sur les listes, un curseur de pagination qui renvoie des doublons et des trous, un quota plus élevé ; l'« Option API étendue » facturée des jours sous le quota |
| Recherche | 4 | 20 | Un index en retard de plusieurs heures, les accents et les majuscules, des filtres, la recherche dans les pièces jointes |
| Exports PDF et Markdown | 3 | 15 | Un export Markdown cassé, un export PDF d'une tâche coupé, un seul PDF pour tout un projet |
| Discord | 4 | 25 | Des notifications qui se taisent, un rendu cassé, un fil par tâche, créer une tâche depuis Discord |
| Automatisations (4.13) | 2 | 10 | Une automatisation qui s'exécute deux fois, des déclencheurs sur une échéance |
| Portail client (4.13) | 2 | 10 | Des tâches privées et des commentaires internes montrés au client ; la validation et les commentaires du client |

- **Le wiki d'abord.** Trois nouveaux modules (Spart AI, les automatisations, le portail client), le quota d'API par
  offre et l'« option API étendue » avec ses lignes de facture, ce que la recherche indexe, les deux exports,
  Discord, la version 4.13 et les éléments de backlog BL-28 à BL-35 ont été écrits dans le canon et le wiki avant
  tout emplacement ou texte. Les pages décrivent le comportement documenté et n'annoncent jamais un bug : un
  signalement qui contredit le wiki (« une exécution par événement, pas de boucle » pour les automatisations) se lit
  donc comme un bug.
- **Aucun chiffre là où les prompts de l'agent peuvent le voir.** Les lignes de modules du canon sont écrites dans
  les prompts de l'agent, et tout chiffre présent dans un prompt devient un chiffre que le modèle a le droit
  d'écrire. Un premier jet y mettait les quotas et les prix, et le test qui refuse un chiffre inventé a échoué ; ils
  ne vivent plus que dans le wiki et le fichier de l'entreprise.
- **Chaque sujet a un bug S1** selon les étiquettes, à côté de demandes à rapprocher (BL-22, BL-30 à BL-35) et de
  besoins nouveaux.
- **Des pièges délibérés**, chacun testant un jugement :
  - l'**export PDF d'un projet** (une demande nouvelle) et le bug du PDF d'une tâche sont, par leurs mots, les thèmes
    les plus proches de l'**export PDF du Gantt** : ils doivent rester à part (un autre objet, et les textes ne
    parlent jamais du Gantt) ;
  - la **demande de quota** (plus de requêtes par jour dans l'offre) face au **bug de facturation de l'API** (une
    facture qui enfreint la règle documentée) : une demande et un bug sur la même option ;
  - **Discord face aux doublons Slack** : ni Slack ni doublon dans les textes Discord ;
  - **des commentaires sous le mauvais ticket** : une demande d'outils d'action MCP postée sous l'élément des outils
    de lecture, et une demande de création de tâches depuis Discord postée sous l'élément des fils : aucune ne doit
    être rapprochée du ticket sous lequel elle se trouve.
- **Le pic du Gantt reste le seul.** Aucun thème de la troisième vague n'a plus de 3 retours sur les 14 derniers
  jours, et aucune union de thèmes voisins ne fait de pic (vérifié par script). L'export PDF du Gantt reste à 24
  contre 8 ; même une fusion erronée avec un thème d'export le laisserait en pic (26 contre 11), avec des preuves
  seulement plus troubles.
- **Les 316 premiers retours n'ont pas bougé.** Un script compare l'emplacement, les étiquettes et le texte de
  chaque retour antérieur avec des copies prises avant la vague : 0 changé, 170 ajoutés.

Ce que René a fait de cette vague à sa première analyse, pièges compris, est mesuré sur
[Évaluations](/fr/foundations/evaluations/#vague-3--la-première-analyse-mesurée).

## Volumes par canal

| Canal | Vague 1 | Vague 2 | Vague 3 | Total |
|---|---|---|---|---|
| E-mails | 98 | 13 | 53 | 164 |
| Tickets Intake | 79 | 15 | 63 | 157 |
| Commentaires Plane | 45 | 5 | 17 | 67 |
| Commentaires in-app | 51 | 10 | 37 | 98 |
| **Total** | **273** | **43** | **170** | **486** |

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
sera publié ici. Les 43 textes de la seconde vague et les 170 de la troisième ont été rédigés par des agents et relus
par Claude ; leur relecture humaine reste à faire.
:::

## Le chargement dans les outils

`make seed` dépose le jeu figé là où un PO le trouverait. N'y entre que ce qu'un vrai outil contiendrait : jamais une
étiquette de référence (thème, signal, résultat attendu), qui reste réservée aux évaluations.

| Outil | Ce qui y est déposé |
|---|---|
| Plane, projet « Cadenza » (CAD) | Les 35 éléments du backlog (stories rédigées, critères d'acceptation, estimations), les 157 tickets Intake, les 67 commentaires sous l'élément qu'ils concernent |
| Mailpit | Les 164 e-mails envoyés en SMTP à la boîte support, avec leur date d'origine |
| Stockage | Les 98 commentaires in-app, un fichier JSON chacun, comme le widget les déposerait |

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
