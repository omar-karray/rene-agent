---
title: Vue d'ensemble du produit
description: Ce que le Product Owner voit et fait dans René, de la boîte de réception au backlog.
---

René s'adresse à **Camille**, PO fictive de Cadenza. Le lundi matin, elle ouvre René plutôt que trois
boîtes de réception.

<figure class="diagram">

```mermaid
flowchart TD
  accTitle: Le parcours d'un retour client
  accDescr: Trois canaux alimentent les trois blocs : les e-mails de Mailpit, les tickets de Plane Intake, les commentaires de Plane et de l'application. Comprendre trouve les thèmes, les tendances et les preuves citées ; Arbitrer classe avec RICE et MoSCoW, calculés par le code ; Formaliser rédige les user stories et leurs critères Gherkin. Le PO modifie, approuve ou rejette ; alors seulement un work item est créé dans le backlog Plane, lié à ses preuves.
  subgraph channels [Canaux]
    mail[E-mails<br/>Mailpit]
    tickets[Tickets<br/>Plane Intake]
    comments[Commentaires<br/>Plane et in-app]
  end
  subgraph blocks [Les trois blocs]
    direction LR
    understand[Comprendre<br/>thèmes, tendances, preuves citées]
    prioritize[Arbitrer<br/>RICE, MoSCoW, calculés par le code]
    formalize[Formaliser<br/>user stories, critères Gherkin]
    understand --> prioritize --> formalize
  end
  subgraph human [Rien dans Plane sans le PO]
    direction LR
    po[Le PO valide<br/>modifie, approuve ou rejette]
    plane[Backlog Plane<br/>work item créé, lié à ses preuves]
    po --> plane
  end
  channels --> blocks --> human
  class mail,tickets,comments src
  class understand,prioritize,formalize step
  class po po
  class plane ext
```

<figcaption>Le parcours d'un retour client. Le LLM lit et écrit (sortie structurée, citations), le code calcule (scores, dates), rien n'arrive dans Plane sans le PO.</figcaption>
</figure>


## Les canaux

| Canal | Dans la démo | Comment l'agent le lit |
|---|---|---|
| E-mails | Mailpit, une fausse messagerie (serveur SMTP de test avec une API) | API REST de Mailpit |
| Tickets | La file de tri *Intake* de Plane | API REST de Plane |
| Commentaires | Commentaires sur les éléments du backlog dans Plane, et commentaires in-app déposés dans le stockage | API de Plane et stockage S3 |

## Les écrans prévus

Les textes de l'interface sont en français par défaut, avec une version anglaise. Sept écrans : les six ci-dessous
et l'[état du système](#létat-du-système), déjà construit ; plus l'assistant, une fenêtre sur chaque écran, et un
panneau qui montre le travail de l'agent en direct.

| Écran | Ce que le PO y fait |
|---|---|
| **Accueil** | Voir ce qui a changé depuis la dernière visite, et l'envoyer comme digest hebdomadaire ([plus bas](#laccueil--ce-qui-a-changé-depuis-votre-dernière-visite)). |
| **Insights** | Voir les thèmes : volume, tendance, pic, sentiment, citations ; cliquer pour lire les retours d'origine. |
| **Priorisation** | Un tableau classé (RICE, MoSCoW ou valeur/effort), chaque facteur modifiable, un tiroir « Pourquoi ? » avec la justification et les preuves. |
| **User stories** | Relire la story proposée, la corriger, puis *Valider et envoyer dans Plane*, *Régénérer* ou *Rejeter*. |
| **Flux** | Tous les retours à gauche, le backlog Plane à droite : choisir un côté pour voir où il mène, ou ce qu'il y a derrière ([Flux](/fr/product/flux/)). |
| **Assistant** (une fenêtre sur chaque écran) | Poser des questions en français sur les retours, le classement, les bugs ou une story ; chaque chiffre vérifié par le code ; rédiger une story sur demande, jamais l'envoyer ([l'assistant](/fr/product/assistant/)). |
| **Réglages** | Basculer entre le modèle local, le modèle cloud et le rejeu, sans redémarrage ; voir l'état de chaque service. |

L'en-tête affiche toujours **quel modèle a répondu**, avec le temps et le coût de chaque exécution.

### Comment lire les écrans

Une couleur dit au PO qui a fait quoi. **Le violet, c'est le modèle** : le nom d'un thème, le titre d'une demande,
une explication, un niveau d'Impact, un brouillon de story, les réponses de René et la lecture d'un retour par l'IA
portent un accent violet et une puce « IA · gemma-4 · run #n » qui ouvre le fournisseur, le modèle, les prompts,
l'exécution et sa date. **Le neutre, c'est le code** : comptes, Reach, RICE, rangs et dates, parfois marqués
« calculé ». **Le texte client n'est jamais violet** : ce sont des données. Pourquoi, et ce que l'API renvoie
derrière la puce : [Confiance et sécurité](/fr/product/trust/#ce-que-le-modèle-a-écrit-en-violet).

### Les trois premiers écrans (version simple)

Insights, Priorisation et User stories fonctionnent déjà dans une version simple, pour que tout le parcours se fasse
au clic. Les graphiques, le tiroir « Pourquoi ? » et les badges INVEST viendront ensuite.

- **Insights** liste les thèmes, du plus large au plus petit : le problème utilisateur, le nombre de retours, de
  comptes distincts et par canal, la demande liée (avec sa référence au backlog quand elle rejoint un ticket existant)
  et jusqu'à trois citations, les plus proches du centre du thème
  d'abord. Un thème en hausse porte un badge « En hausse » avec son nombre de retours des 14 derniers jours contre
  les 14 d'avant. Un retour signalé comme tentative de donner des instructions à l'IA n'est jamais cité : il est
  listé à part dans un bloc « Retour signalé », le message entier derrière « Voir le message ». La demande d'un thème de
  bugs porte sa gravité, par exemple « Bug · S1 », avec les faits qui la fondent : les deux critères et leurs nombres
  de comptes, le premier et le dernier signalement, les signalements des 14 derniers jours, et les identifiants des
  signalements lus, repliés ([tri des bugs](/fr/product/understand/#le-tri-des-bugs-construit)). Aucun nom ni e-mail
  d'auteur n'est affiché.
- **Priorisation** affiche le tableau classé (Reach, Impact, Confiance, Effort, RICE, quadrant, MoSCoW avec sa raison,
  signaux). Chaque ligne s'ouvre sur l'explication du modèle (grisée quand le classement a bougé depuis), le détail de
  chaque facteur et la correction du PO : niveau d'Impact, Effort en points et plafond MoSCoW. Une correction reclasse
  aussitôt et porte la marque « PO » ; elle peut être effacée. Une lentille stratégique repondère Reach. Sous le tableau, les
  bugs sont listés à part, « Bugs : en triage par gravité, jamais classés », les plus graves d'abord, avec le même
  badge et les mêmes faits ; suivent les demandes impossibles à classer, avec la raison. *Relancer l'analyse des priorités*
  montre le passage en direct, étape par étape, et recharge le classement à la fin ; une page rechargée en plein
  passage le retrouve ([comment la lancer](/fr/product/prioritize/#comment-la-lancer)).
- **User stories** : choisir une demande (les bugs sont listés mais ne se rédigent pas), *Rédiger la story* (le brouillon,
  sa critique INVEST et son estimation : 3 à 7 appels au modèle, environ une minute sur le modèle local), corriger les mots (titre, phrase en trois parties, 2 à 6 critères
  d'acceptation, hors périmètre, dépendances, questions ouvertes), puis *Valider et envoyer dans Plane*, *Régénérer* ou
  *Rejeter*. La persona et les preuves sont affichées mais ne se modifient pas. Après validation, la page affiche la
  référence Plane (par exemple CAD-185). Une story se rouvre par son numéro.

## L'accueil : ce qui a changé depuis votre dernière visite

La première chose que Camille lit le lundi n'est pas un tableau de totaux, mais ce qui est **nouveau**. L'accueil
s'ouvre sur « Depuis votre dernière visite », la semaine qui précède l'horloge de démo (la dernière visite est fixe,
il n'y a pas de table des visites) :

- les **nouveaux retours**, par canal et par compte, les comptes les plus actifs d'abord, chaque nombre à un clic
  des retours qui le composent ; ceux signalés comme instructions adressées à une IA sont comptés à part ;
- les **nouveaux thèmes** et les **thèmes en hausse**, avec leurs chiffres sur deux quinzaines ;
- les **bugs S1 et S2**, avec leur premier signalement et les signalements depuis la visite ;
- **où en est l'agent** : les derniers passages d'analyse et de priorisation, et les stories par statut.

Mesuré sur l'état de référence, sans appel au modèle : du 27 nov. au 4 déc., 46 nouveaux retours (e-mail 19, Intake
13, commentaires 7, in-app 7) de 31 comptes, aucun signalé, aucun nouveau thème, un thème en hausse (l'export PDF du
Gantt, 23 contre 9), le bug Android en S1 (6 comptes, premier signalement le 12 nov.) et le bug des webhooks en S2
(3 comptes, 24 oct.).

**Le digest hebdomadaire.** « Envoyer le digest » envoie les mêmes nouvelles en e-mail, en français, via Mailpit, à
une adresse fictive en `.test`, jamais à la boîte du support : il n'est donc jamais relu comme un retour. Objet, par
exemple : « René · depuis le 27 nov. 2026 : 46 retours, 0 nouveau thème, 2 bugs S1/S2 ».

- **Écrit par le code, pas par le modèle** : des nombres, des titres et des liens, issus du même calcul que
  l'accueil (`GET /home/since`, `POST /digest/send`), si bien que l'e-mail ne contredit jamais l'écran. Rien n'y
  demande de jugement, et le code ne peut pas inventer un chiffre.
- **Aucun texte client** : un retour signalé apparaît comme un nombre, jamais par ses mots ; ni auteur, ni e-mail
  de client ; chaque valeur est échappée.
- **Pas de chiffre de « temps gagné » ni de classement qui bouge sur l'accueil** : nous ne savons pas mesurer le
  temps gagné, donc nous n'en affichons pas.

## Le cadre de l'application

Chaque écran s'affiche dans le même cadre, **en français par défaut, ou en anglais** :

- **l'en-tête** porte le nom du produit, la navigation, le **badge du modèle**, un **menu de langue** (Français,
  English) et un **menu de thème** (clair, sombre, ou celui du système, par défaut). Les deux choix sont mémorisés
  dans le navigateur d'une visite à l'autre, et la page s'ouvre dans le bon thème, sans éclair. La langue ne concerne
  que l'interface : le contenu produit à partir des retours clients (thèmes, stories, justifications) reste en
  français, comme les retours eux-mêmes. Dans les deux thèmes, l'écran reste noir, blanc et gris ; sa seule couleur
  propre est le violet de ce que le modèle a écrit ([provenance](/fr/product/trust/#ce-que-le-modèle-a-écrit-en-violet)) ;
- **le badge du modèle** dit quel modèle répond, par exemple
  « Modèle : Local · gemma-4-26b-a4b-qat ». Le badge se met à jour tout seul toutes les 30 secondes. Il passe au rouge
  si le modèle actif ne répond pas (« injoignable », « mal configuré », « modèle absent »), au violet en mode
  **Rejeu** (les réponses viennent d'enregistrements, aucun modèle n'est appelé). Un clic ouvre l'état du système ;
- **la navigation** liste Insights, Priorisation, User stories, Réglages et État du système. Un écran pas encore
  construit reste cliquable : il ouvre une page « À venir » qui dit ce qu'il fera, et porte la mention « bientôt » dans
  le menu. Les adresses sont donc fixées dès maintenant ;
- la console développeur reste accessible par un lien discret en bas de page.

## L'état du système

La page **État du système** (`/etat`) répond à la question « est-ce que tout marche ? » sans jargon :

- un état global : *Tout fonctionne*, *Fonctionnement dégradé* (un service répond mal ou un service optionnel est
  arrêté) ou *Service indisponible* (un service indispensable ne répond pas) ;
- une ligne par service vérifié (base de données, stockage, messagerie, Plane, modèles), avec son état, s'il est
  indispensable ou optionnel, son temps de réponse et un détail en clair ;
- l'heure de la **dernière vérification**, une actualisation automatique toutes les 15 secondes et un bouton
  *Vérifier maintenant*.

Quand le système est indisponible, l'API répond quand même avec le détail complet : la page affiche alors ce détail
plutôt qu'une erreur. Si l'API elle-même ne répond pas, la page le dit simplement et réessaie toute seule. Le nom de
chaque service suit la langue choisie ; le détail renvoyé par l'API reste en français.

## Ce qui est construit aujourd'hui

- **Les fondations** : la [stack](/fr/foundations/stack/), la [couche LLM](/fr/foundations/llm/), le
  [stockage](/fr/foundations/storage/), la [couche de données](/fr/foundations/data/) et le
  [jeu de données](/fr/foundations/dataset/).
- **[Comprendre](/fr/product/understand/)** : la collecte des quatre canaux, l'extraction par le modèle et le
  regroupement en thèmes (les nouveaux retours rejoignent les thèmes existants, les thèmes en hausse sont signalés),
  puis une demande par besoin, rapprochée du backlog Plane ; les demandes de type bug reçoivent une gravité (S1 à
  S3), calculée à la lecture (`GET /triage`).
- **[Arbitrer](/fr/product/prioritize/)** : le calcul RICE, valeur/effort et MoSCoW par le code, et les étapes du modèle
  (Impact, proposition MoSCoW, explication).
- **[Formaliser](/fr/product/formalize/)** : le brouillon de la story, sa critique INVEST et ses révisions, son
  estimation relative, la validation par le PO et l'envoi dans Plane, vérifiés sur la pile (un seul work item créé
  dans Plane).
- **L'interface** : le cadre de l'application, le badge du modèle, l'état du système, les trois premiers écrans
  dans leur version simple, la page [Flux](/fr/product/flux/) (tous les retours à côté du backlog Plane) et la
  fenêtre de l'[assistant](/fr/product/assistant/).

Ces blocs se lancent aujourd'hui depuis les écrans, par l'API ou en ligne de commande. Un premier parcours complet
de bout en bout, de la collecte au work item dans Plane, est passé sur le modèle local
([la première porte](/fr/approach/path/#la-première-porte--en-local-seulement-pour-linstant)). Restent à venir les
écrans de travail complets et les Réglages, puis le même parcours sur le modèle cloud.
