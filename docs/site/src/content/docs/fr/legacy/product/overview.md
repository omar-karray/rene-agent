---
banner:
  content: 'Page historique, gardée le temps de reconstruire la documentation en trois sections : <a href="/fr/core/">Core</a>, <a href="/fr/console/">Console</a> et <a href="/fr/app/">René App</a>.'
pagefind: false
title: Vue d'ensemble du produit
description: Ce que le Product Owner voit et fait dans René, de la boîte de réception au backlog.
---

René s'adresse à **Camille**, PO fictive de Cadenza. Le lundi matin, elle ouvre René plutôt que trois
boîtes de réception.

<figure class="diagram">

```mermaid
flowchart TD
  accTitle: Le parcours d'un retour client
  accDescr: Trois canaux alimentent les trois blocs : les e-mails de Mailpit, les tickets de Plane Intake, les commentaires de Plane et de l'application. Comprendre trouve les thèmes, les tendances et les preuves citées ; Arbitrer classe avec RICE et MoSCoW, calculés par le code ; Formaliser rédige les user stories et leurs critères Gherkin. Le PO modifie, approuve ou rejette ; alors seulement un élément du backlog est créé dans Plane, lié à ses preuves.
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
    plane[Backlog Plane<br/>élément du backlog créé, lié à ses preuves]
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

## La chaîne : d'un retour au backlog

René suit une seule chaîne d'objets, et ses écrans la suivent dans le même ordre. Le message d'un client rejoint un
**thème** ; le thème donne une **demande** ; la demande est classée, puis devient une **story** ; le PO valide la
story, et alors seulement elle devient un élément du backlog Plane. Chaque demande garde ses **preuves** : les retours
qui la fondent, chacun avec les mots exacts du client.

<figure class="diagram">

```mermaid
flowchart TD
  accTitle: La chaîne des objets dans René
  accDescr: Un retour rejoint un thème quand au moins 4 retours se ressemblent ; chaque thème donne une demande, et un besoin précis qui n'entre dans aucun thème donne une demande à lui seul. Chaque demande garde ses preuves, une citation exacte par retour. René rédige une story à partir d'une demande ; le PO la valide, et alors seulement un élément du backlog est créé dans Plane.
  feedback[Retour<br/>le message d'un client]
  theme[Thème<br/>regroupé par le code]
  request[Demande<br/>rapprochée du backlog]
  evidence[Preuves<br/>une citation exacte chacune]
  subgraph toplane [Rien dans Plane sans le PO]
    direction LR
    story[Story<br/>rédigée par René]
    approve[Le PO valide]
    plane[Élément du backlog<br/>dans Plane]
    story --> approve --> plane
  end
  feedback -- 4 semblables ou plus --> theme
  theme -- une chacun --> request
  feedback -. besoin isolé .-> request
  feedback --- evidence
  evidence --- request
  request --> toplane
  class feedback,evidence src
  class theme,request,story step
  class approve po
  class plane ext
```

<figcaption>La chaîne que suivent les écrans : retour, thème, demande, story, Plane, avec les preuves gardées sur chaque demande.</figcaption>
</figure>

## Les briques

Les mots qu'un PO rencontre dans René, en clair, avec leur nom dans l'interface.

- **Retour** : un message venu de l'un des quatre canaux : un e-mail au support, un ticket Intake, un commentaire
  sur un élément du backlog, un commentaire in-app. Les mots du client sont gardés tels quels. Sur la même ligne,
  René enregistre sa **lecture** du message : son type (bug, demande de fonctionnalité, ergonomie, question,
  compliment, risque de départ), son urgence de 1 à 3, son sentiment, sa langue, les besoins qu'il exprime et une
  citation clé, recopiée mot pour mot du texte et vérifiée par le code. Un message qui tente de donner des
  instructions à une IA est signalé ([Confiance et sécurité](/fr/legacy/product/trust/)).
- **Thème** : des retours qui disent la même chose. C'est **le code** qui les regroupe, pas le modèle : deux groupes
  se rejoignent tant que la distance cosinus moyenne entre leurs retours reste au plus de 0,395, et un groupe ne
  devient un thème qu'avec au moins 4 retours. Les groupes plus petits restent hors des thèmes. **Le modèle** donne
  ensuite son nom à chaque thème et écrit son résumé et son problème utilisateur. Un nouveau retour rejoint un thème
  existant par la même règle ([Comprendre](/fr/legacy/product/understand/#les-thèmes-construits)).
- **Demande** : un besoin que l'équipe pourrait construire ou corriger, et l'objet auquel tout le reste se rattache.
  Il y en a une par thème. Un besoin précis qui n'entre dans aucun thème reçoit sa propre demande, pour qu'une voix
  isolée mais forte ne se perde pas ; les écrans la marquent « signal isolé ». Chaque demande est rapprochée du
  backlog Plane : elle pointe vers un élément existant du backlog, ou n'est pas encore au backlog. Son type est
  **fonctionnalité** ou **bug** : un thème fait surtout de signalements de bugs donne un bug.
- **Preuves** : le lien entre une demande et chaque retour qui la fonde, avec la citation retenue pour ce retour :
  les mots du client. Un retour fonde une demande au plus, si bien que Reach ne le compte jamais deux fois. Un retour
  signalé reste dans les preuves, mais sa citation n'est jamais montrée.
- **Score** : la place d'une demande dans le classement, calculée par **le code** : RICE, MoSCoW et valeur/effort.
  Le modèle ne fait que juger le niveau d'Impact et proposer un plafond MoSCoW ; le code vérifie chaque nombre et
  applique la capacité du sprint ([Arbitrer](/fr/legacy/product/prioritize/)). **Un bug n'est jamais classé** : le code lui
  donne une gravité de S1 à S3 à partir de ses signalements, et il part en triage.
- **Story** : une user story que René rédige à partir d'une demande de fonctionnalité et de ses preuves : une persona
  tirée des preuves, la phrase en trois parties, des critères d'acceptation Gherkin. Elle passe une critique INVEST et
  jusqu'à deux révisions, et reçoit une estimation en points face à des stories déjà estimées. Elle reste un
  brouillon tant que le PO ne l'a pas validée ; alors seulement elle part dans Plane, comme élément du backlog
  ([Formaliser](/fr/legacy/product/formalize/)).
- **Run** : un passage numéroté de l'agent : une analyse, une priorisation, une story. Tout ce que le modèle a écrit
  porte le run qui l'a écrit, dans une puce comme « René · gemma-4 · run #n ».

## Les écrans

L'interface est en français par défaut, avec une version anglaise. La navigation principale compte six pages et suit
la chaîne, dans l'ordre où le pipeline la parcourt : **Tableau de bord · Flux · Analyse · Demandes · Priorisation ·
Stories**. Les réglages et l'état du système ne font pas partie de la chaîne : ils sont dans l'en-tête, l'engrenage
pour les **Réglages**, le badge du modèle pour l'**État du système**. René, l'assistant, est une fenêtre sur chaque
écran ([l'assistant](/fr/legacy/product/assistant/)).

**Une question par page.** Chaque page de la navigation répond à une question que se pose le PO, et ne contient que
ce qui y répond :

| Page | Question | Ce qu'elle contient |
|---|---|---|
| **Tableau de bord**, `/` | « Qu'est-ce qui m'attend aujourd'hui ? » | Cinq tuiles de comptes, « À traiter », « Ce qui monte », « Qui parle », l'état de René sur une ligne |
| **Flux**, `/flux` | Où est allé ce retour, et qui est derrière cet élément du backlog ? | Tous les retours à côté du backlog Plane, les liens entre eux |
| **Analyse**, `/analyse` | « Qu'est-ce que René a compris ? » | Les thèmes, une carte chacun ; ce qui ne forme aucun thème, dans « Hors thème » |
| **Demandes**, `/demandes` | « Quels besoins existent ? » | Toutes les demandes, fonctionnalités et bugs, dans un seul tableau |
| **Priorisation**, `/priorisation` | « Dans quel ordre ? » | Le classement des fonctionnalités ; le tri des bugs, à part |
| **Stories**, `/stories` | Quelle story part dans Plane ? | Les brouillons à relire, corriger et valider, et les stories envoyées ou rejetées |

Chaque page s'ouvre sur un titre qui nomme ce qu'elle montre et une ou deux phrases qui disent qui fait quoi (René,
le code, le PO) et quoi y faire.

| Page | Adresse | Ce qu'elle dit en tête |
|---|---|---|
| **Tableau de bord** | `/` | « Ce qui vous attend aujourd'hui. Le code compte les retours, trie les bugs et repère ce qui monte ; René lit chaque retour et rédige les thèmes, les demandes et les stories. Ouvrez une ligne pour l'aperçu. » |
| **Flux** | `/flux` | « Les retours clients à gauche, à mesure qu'ils arrivent, avec la lecture de René ; le backlog Plane à droite. Cliquez un retour pour l'ouvrir dans le panneau et voir où il a mené, ou un élément du backlog pour ne garder que les retours derrière lui. » |
| **Analyse** | `/analyse` | « Ce que René a compris des retours. René lit chaque retour, le code regroupe ceux qui disent la même chose, René nomme chaque groupe ; ce qui ne forme aucun thème est dans « Hors thème ». Cliquez un thème pour l'aperçu, ↗ pour sa page. » |
| **Demandes** | `/demandes` | « Toutes les demandes rédigées par René : jusqu'à deux par thème, une fonctionnalité et un bug (quand ses signalements viennent d'assez de comptes, règle du code), ou une par besoin isolé. Leur ordre se décide dans Priorisation. Cliquez une demande pour l'aperçu, ↗ pour sa page. » |
| **Priorisation** | `/priorisation` | « Dans quel ordre construire. Le code classe les fonctionnalités (RICE, MoSCoW, valeur/effort) ; René juge l'Impact, et la taille quand le backlog n'en donne pas. Les bugs ne sont jamais classés : le code les trie par gravité. Cliquez une demande pour l'aperçu, ↗ pour sa page. » |
| **Stories** (titre « User stories ») | `/stories` | « Rédigées par René à partir d'une demande, vérifiées INVEST et estimées. Relisez, corrigez les mots, validez : rien ne part dans Plane sans votre validation. » |
| **Réglages**, l'engrenage | `/reglages` | « Le modèle qui répond et le stockage utilisé. Un changement s'applique tout de suite, sans redémarrage, jusqu'au prochain redémarrage de l'API. » |
| **État du système**, le badge du modèle | `/etat` | « Les services dont René dépend, vérifiés toutes les 15 secondes. Si un écran ne répond plus, voyez ici quel service est en cause. » |

Les anciennes adresses marchent toujours, déplacées de façon définitive (HTTP 308), chacune droit vers sa page, le
reste de l'adresse conservé : `/insights` et `/themes` mènent à `/analyse` (`/themes?theme=3` ouvre
`/analyse?theme=3`), `/themes/3` à `/analyse/themes/3`, et les anciens onglets du classement de Demandes à
Priorisation (`/demandes?tab=bugs` ouvre `/priorisation?tab=bugs`). `/demandes?request=12` reste sur Demandes, le
panneau de la demande ouvert.

### Tableau de bord

Ce qui attend le PO aujourd'hui, de haut en bas ([plus bas](#le-tableau-de-bord--ce-qui-attend-le-po-aujourdhui)) :

- la fenêtre « Depuis votre dernière visite » et le bouton « Envoyer le digest » ;
- **cinq petites tuiles**, un nombre et une ligne chacune, chacune un lien vers sa page : les nouveaux retours et le
  nombre de comptes (vers Flux), les thèmes et combien sont en hausse (vers Analyse), les bugs et combien sont
  bloquants (vers le tri des bugs de Priorisation), les demandes et combien sont classées (vers Demandes), les
  stories et combien sont à relire (vers Stories) ;
- **« À traiter »** : une ligne par élément, dans un ordre fixé par le code : les bugs S1, les thèmes en hausse, les
  stories qui attendent la relecture du PO, puis les bugs S2, qui complètent la liste jusqu'à six lignes (les trois
  premiers groupes sont toujours montrés en entier). Chaque ligne ouvre le panneau latéral : un bug ouvre sa
  demande, un thème le thème, une story la story. Suivent les liens pour voir tous les bugs, les thèmes et les
  stories ;
- **« Ce qui monte »** : au plus cinq thèmes qui ont plus de retours ces 14 derniers jours que les 14 d'avant, la
  plus forte hausse en tête (à égalité, le plus de retours récents d'abord, puis le plus petit identifiant, pour que
  l'ordre ne bouge jamais entre deux chargements des mêmes données), chacun avec ses barres sur 8 semaines ; un clic
  ouvre le panneau du thème ;
- **« Qui parle »** : les retours de la fenêtre par canal, en une barre empilée, et les cinq comptes les plus
  actifs ;
- **l'état de René**, une ligne discrète en bas : le dernier passage d'analyse, le dernier passage de priorisation,
  le modèle actif.

La vue d'ensemble qui ouvrait la page Thèmes (sa ligne de synthèse et « À regarder ») est désormais ici.

### Flux

Tous les retours à gauche, le backlog Plane à droite : choisir un côté pour voir où il mène, ou ce qu'il y a
derrière ([Flux](/fr/legacy/product/flux/)). Un retour s'ouvre dans le panneau latéral, par-dessus la colonne du
backlog ; sa ligne reste en surbrillance.

### Analyse

Ce que René a compris des retours. Deux onglets, le choix gardé dans l'adresse (`?tab=hors-theme`) :

- **« Thèmes »** (par défaut) : une carte compacte par thème, du plus large au plus petit : son nom et son problème
  utilisateur (ceux du modèle), son nombre de retours, de comptes et de canaux, une courbe sur 8 semaines, son
  sentiment et ses badges : « En hausse », l'état de sa demande (« Déjà au backlog : CAD-7 », « Pas encore au
  backlog », ou la gravité d'un bug, « Bug · S1 ») et le nombre de retours signalés. Le nom du thème l'ouvre dans le
  panneau latéral, le titre de sa demande ouvre la demande ; « Voir les n retours » ouvre le panneau du thème à ses
  retours. Sous les cartes, « 9 demandes hors thème → » ouvre l'autre onglet.
- **« Hors thème »** : ce que le regroupement a laissé seul, dit simplement. D'abord les retours qui ne sont dans
  aucun thème, comptés par l'API (aujourd'hui « 88 retours sur 486 ne sont dans aucun thème ») : trop isolés, ou
  trop différents des autres ; ils restent dans le Flux. Puis les demandes qu'aucun thème ne porte, marquées
  « signal isolé », 9 aujourd'hui : rédigées par René comme les autres, et classées avec elles dans Priorisation.

La page ne contient que les thèmes : la vue d'ensemble et ce qu'il faut regarder d'abord sont sur le tableau de
bord. Le bouton « Injecter un signal » de la démo en direct est dans son en-tête
([Comprendre](/fr/legacy/product/understand/#-injecter-un-signal---des-clients-qui-écrivent-en-direct-construit)).

### Demandes

Quels besoins existent : le catalogue de **toutes** les demandes, des deux types, une ligne de tableau compacte
chacune (41 aujourd'hui : 30 fonctionnalités, 11 bugs). Un thème donne jusqu'à deux demandes, une de
**fonctionnalité** et une de **bug**, et un besoin isolé une demande de fonctionnalité ; René rédige leurs titres, le
code décide quels retours appuient laquelle : les signalements de bug d'un thème forment une demande bug à part dès
deux comptes distincts, ou quand le thème ne contient rien d'autre
([Deux demandes par thème](/fr/legacy/product/prioritize/#deux-demandes-par-thème)).

- **Filtre et recherche.** « Toutes · Fonctionnalités · Bugs », gardé dans l'adresse (`?kind=feature`,
  `?kind=bug`), et une recherche dans les titres des demandes et les noms des thèmes (chaque mot doit y être, sans
  tenir compte des accents).
- **L'ordre, fixé par le code.** Le plus de comptes derrière la demande d'abord, puis le plus de preuves, puis le
  plus petit identifiant, pour que deux chargements des mêmes données donnent toujours la même liste. Pas de rang
  ici : l'ordre du travail se décide dans Priorisation.
- **Une ligne.** Le type (« Bug · S1 », S2 ou S3 selon le tri, ou « Fonctionnalité ») ; le titre, rédigé par René
  (en violet), avec son thème (un clic ouvre le panneau du thème) ou « signal isolé » ; les comptes derrière elle
  (les comptes distincts de ses preuves, comptés en SQL, renvoyés par `GET /requests` dans `accounts`) ; son nombre
  de preuves ; où elle en est dans le backlog (« Au backlog : CAD-7 », y compris l'élément créé par une story
  envoyée dans Plane, ou « Pas encore au backlog ») ; ses stories ; et son rang, « n° 3 », quand elle est classée,
  qui mène à Priorisation. Un bug n'affiche pas de rang : il est trié, jamais classé.
- Un clic sur le titre ouvre la demande dans le panneau latéral (`?request=12`) ; ↗ ouvre sa page complète,
  `/demandes/[id]`.

### Priorisation

Dans quel ordre construire. Le code classe les fonctionnalités (René juge l'Impact, et la taille quand le backlog
n'en donne pas) ; le code trie les bugs par gravité. Deux onglets, le choix gardé dans l'adresse (`?tab=bugs`) :

- **« Classement »** (par défaut) : les demandes de fonctionnalité classées sous une lentille stratégique et à la
  capacité du sprint, dans trois cadres (RICE, MoSCoW, valeur/effort). L'Impact et l'Effort se corrigent dans le
  tableau ; « Pourquoi ? » ouvre le panneau de la demande à l'explication du modèle, au détail de chaque facteur et
  aux corrections du PO. Une correction reclasse aussitôt et porte la marque « PO » ; elle peut être effacée.
  « Relancer l'analyse des priorités » montre le passage en direct et recharge le classement à la fin. Sous le
  classement, les demandes pas encore classées, chacune avec sa raison. Une demande qu'aucun thème ne porte est
  marquée « signal isolé ». Chaque titre ouvre la demande dans le panneau latéral.
- **« Bugs · triage »** : les bugs, que le classement ne prend jamais, du plus grave au moins grave, chacun avec son
  badge de gravité (« Bug · S1 ») et les faits qui la fondent ([tri des bugs](/fr/legacy/product/understand/#le-tri-des-bugs-construit)).

Les deux onglets restent chargés : une lentille ou une capacité d'essai survit à un coup d'œil sur les bugs. Le
classement était un onglet de la page Demandes, et `/priorisation` y menait ; les anciennes adresses du classement
mènent désormais ici.

### Stories

Les stories par onglets, ce qui attend le PO d'abord : « En attente », « Envoyées », « Rejetées », « Toutes ».
Choisir une demande et « Rédiger la story » : le brouillon, sa critique INVEST et son estimation, 3 à 7 appels au
modèle, environ une minute sur le modèle local. Corriger les mots (titre, phrase en trois parties, 2 à 6 critères
d'acceptation, hors périmètre, dépendances, questions ouvertes), puis « Valider et envoyer dans Plane »,
« Régénérer » ou « Rejeter ». Les bugs sont listés mais ne se rédigent pas. La persona et les preuves sont affichées
mais ne se modifient pas. Une story envoyée affiche « Envoyée dans Plane : CAD-185 ». `/stories?story=1` ouvre une
story dans l'éditeur, `/stories?draft=1` choisit une demande pour un nouveau brouillon.

### Un panneau latéral, une page par objet

Un clic sur un objet dans une liste l'ouvre dans **le panneau latéral**, à droite, sans quitter la page : un retour,
un thème, une demande ou une story ; dans Analyse, toute la carte d'un thème l'ouvre. Le panneau en donne une vue
condensée, sa chaîne en tête. Son en-tête donne le nom de l'objet tel que René l'a écrit, et dessous sa référence
(« Thème #1 ») avec un bouton qui la copie, pour la coller dans le chat de René ; « ↗ » ouvre sa page complète dans
un nouvel onglet (un retour n'en a pas), et « ✕ » ou Échap ferme le panneau ;
le focus revient à la ligne qui l'a ouvert. Un lien dans le panneau (une étape de la chaîne, une demande, une story)
remplace son contenu, et « ← » revient sur ce que le panneau a montré. L'objet ouvert est dans l'adresse, un seul à
la fois : `?feedback=397`, `?theme=1`, `?request=1`, `?story=1`. Le rechargement, le retour et l'avance du
navigateur et un lien partagé le rouvrent. Dans Stories, `?story=` appartient à la page : il ouvre la story dans
l'éditeur.

Un thème et une demande ont aussi leur page, où les liens vers les autres objets ouvrent le panneau :

- **`/analyse/themes/[id]`, un thème** : son nom et son résumé (ceux du modèle, avec le run qui l'a nommé), le problème
  utilisateur, ses chiffres comme sur sa carte, la demande à laquelle il a mené (avec un lien vers les preuves de
  cette demande), ses citations, un bloc « Retours signalés » pour les messages adressés à une IA (jamais cités :
  « Voir le message » ouvre le message entier dans le panneau), puis tous ses retours.
- **`/demandes/[id]`, une demande** : son titre et sa description (ceux du modèle), son type, la gravité d'un bug,
  « signal isolé » quand aucun thème ne la porte ; sa **priorité** : son rang et ses facteurs RICE comme le
  classement les montre, avec « Pourquoi ? », ou la raison pour laquelle elle n'est pas encore classée, ou, pour un
  bug, sa gravité et ses faits, jamais un rang ; où elle en est dans le backlog (l'élément rapproché, ou celui que sa
  story validée a créé) ; ses stories avec leur référence Plane ; puis toutes ses preuves. Son panneau montre la
  même chose, avec « Pourquoi ce rang ? » sur place et ses cinq preuves les plus récentes.

**Le fil de la chaîne.** En tête de chaque vue d'objet, une ligne montre où l'objet se situe : « Retour #397 ›
Thème … › Demande #1 › Story #1 › CAD-185 ». Chaque étape est un lien : le retour, le thème, la demande et la story
s'ouvrent dans le panneau latéral, l'élément du backlog dans Plane. Une étape que l'objet n'a
pas est omise. Avec plusieurs stories, la ligne passe par la plus récente envoyée dans Plane ; la page de la demande
les liste toutes.

**Le panneau des preuves.** Sur la page d'une demande, « Preuves » liste **tous** les retours derrière la demande,
du plus récent au plus ancien, 20 à la fois avec le total (« 1–20 sur 53 »). Chaque ligne montre la citation retenue
(les mots du client, jamais en violet), son canal, sa date, son compte (une entreprise et son segment, jamais une
personne) et « #id », qui ouvre le retour. Une ligne signalée affiche « Retour signalé » et aucun texte : ses mots
étaient adressés à une IA. Ailleurs, un nombre comme « 53 retours à l'appui » mène à ce panneau.

**Une seule vue du retour.** Un retour a la même allure partout où il s'ouvre, dans le panneau latéral sur chaque
page. De haut en bas : la chaîne, le message entier du client, « Lecture de René », « Où il a mené » (son thème et
sa demande, chacun s'ouvrant dans le panneau, avec le rang ou la gravité de la demande), le compte et la source
([ce qu'elle montre](/fr/legacy/product/understand/#un-retour-ouvert--ce-que-rené-a-lu-où-il-a-mené-construit)). La lecture
est « ce que le modèle a compris de ce retour » : une ligne de synthèse composée par le code à partir de ses champs
(« Demande de fonctionnalité · urgence 2/3 · ton négatif — demande : Export PDF du Gantt complet »), puis trois
groupes, « Ce que c'est » (type, urgence, sentiment, langue), « Ce qui est demandé » (les besoins lus) et « La
phrase clé », et une ligne discrète : « Sert au regroupement en thèmes et au rapprochement avec le backlog. » Un
message signalé garde son avertissement et n'est jamais cité.

### Comment lire les écrans

Une couleur dit au PO qui a fait quoi. **Le violet, c'est le modèle** : le nom d'un thème, le titre d'une demande,
une explication, un niveau d'Impact, un brouillon de story, les réponses de René et la lecture d'un retour par René
portent un accent violet et une puce « René · gemma-4 · run #n » qui ouvre le fournisseur, le modèle, les prompts,
l'exécution et sa date. **Le neutre, c'est le code** : comptes, Reach, RICE, rangs et dates, parfois marqués
« calculé ». **Le texte client n'est jamais violet** : ce sont des données. Pourquoi, et ce que l'API renvoie
derrière la puce : [Confiance et sécurité](/fr/legacy/product/trust/#ce-que-le-modèle-a-écrit-en-violet).

Le rang d'une demande s'écrit « n° 3 », jamais « #3 » : « #n » est réservé aux identifiants, comme dans
« Retour #397 » ou « Demande #1 ».

## Le tableau de bord : ce qui attend le PO aujourd'hui

La première chose que Camille lit le lundi n'est pas une page de totaux, mais ce qui est **nouveau** et ce qui
**l'attend**. Le tableau de bord s'ouvre sur « Depuis votre dernière visite », la semaine qui précède l'horloge de
démo (la dernière visite est fixée à 7 jours avant elle, il n'y a pas de table des visites), puis répond à une
question : « Qu'est-ce qui m'attend aujourd'hui ? ».

Ses blocs sont décrits [plus haut](#tableau-de-bord) : les tuiles, « À traiter », « Ce qui monte », « Qui parle »,
où les retours signalés comme instructions adressées à une IA sont comptés à part, et l'état de René. Chaque nombre
est à un clic des objets qui le composent.

Chaque nombre vient de l'API (`GET /home/since`, `/insights/summary`, `/requests`, `/stories`, `/themes`), affiché
tel quel ; le code ordonne les listes ; aucun modèle n'est appelé pour dessiner la page.

Mesuré sur l'état de référence, sans appel au modèle : du 27 nov. au 4 déc., 46 nouveaux retours (e-mail 19, Intake
13, commentaires 7, in-app 7) de 31 comptes, aucun signalé, aucun nouveau thème, un thème en hausse (l'export PDF du
Gantt, 23 contre 9), le bug Android en S1 (6 comptes, premier signalement le 12 nov.) et le bug des webhooks en S2
(3 comptes, 24 oct.).

**Le digest hebdomadaire.** « Envoyer le digest » envoie les mêmes nouvelles en e-mail, en français, via Mailpit, à
une adresse fictive en `.test`, jamais à la boîte du support : il n'est donc jamais relu comme un retour. Objet, par
exemple : « René · depuis le 27 nov. 2026 : 46 retours, 0 nouveau thème, 2 bugs S1/S2 ».

- **Écrit par le code, pas par le modèle** : des nombres, des titres et des liens, issus du même calcul que le
  tableau de bord (`GET /home/since`, `POST /digest/send`), si bien que l'e-mail ne contredit jamais l'écran. Rien
  n'y demande de jugement, et le code ne peut pas inventer un chiffre. Ses liens de pied de page suivent la
  navigation : Analyse (`/analyse`), Demandes, Priorisation, « Bugs S1 et S2 » (`/priorisation?tab=bugs`) et User
  stories.
- **Aucun texte client** : un retour signalé apparaît comme un nombre, jamais par ses mots ; ni auteur, ni e-mail
  de client ; chaque valeur est échappée.
- **Pas de chiffre de « temps gagné » ni de classement qui bouge sur le tableau de bord** : nous ne savons pas
  mesurer le temps gagné, donc nous n'en affichons pas.

## Le cadre de l'application

Chaque écran s'affiche dans le même cadre, **en français par défaut, ou en anglais** :

- **l'en-tête** porte le nom du produit, la navigation (Tableau de bord · Flux · Analyse · Demandes ·
  Priorisation · Stories), le **badge du modèle**, l'**engrenage** qui ouvre les Réglages, un **menu de langue** (Français, English) et un **menu de
  thème** (clair, sombre, ou celui du système, par défaut). Sous 1024 px de large, la navigation se replie dans un
  menu. Les deux choix sont mémorisés dans le navigateur d'une visite à l'autre, et la page s'ouvre dans le bon
  thème, sans éclair. La langue ne concerne que l'interface : le contenu produit à partir des retours clients
  (thèmes, stories, justifications) reste en français, comme les retours eux-mêmes. Dans les deux thèmes, l'écran
  reste noir, blanc et gris ; sa seule couleur propre est le violet de ce que le modèle a écrit
  ([provenance](/fr/legacy/product/trust/#ce-que-le-modèle-a-écrit-en-violet)) ;
- **le badge du modèle** dit quel modèle répond, par exemple
  « Modèle : Local · gemma-4-26b-a4b-qat ». Le badge se met à jour tout seul toutes les 30 secondes. Il passe au rouge
  si le modèle actif ne répond pas (« injoignable », « mal configuré », « modèle absent »), au violet en mode
  **Rejeu** (les réponses viennent d'enregistrements, aucun modèle n'est appelé). Un clic ouvre l'état du système ;
  le modèle lui-même se change dans les Réglages ;
- **les Réglages** (`/reglages`) changent le modèle actif (local, cloud, rejeu ; le cloud reste verrouillé tant que
  la pseudonymisation n'existe pas) et le stockage (S3 ou un dossier local), aussitôt et sans redémarrage, et
  résument la santé des services ;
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

- **Les fondations** : la [stack](/fr/legacy/foundations/stack/), la [couche LLM](/fr/legacy/foundations/llm/), le
  [stockage](/fr/legacy/foundations/storage/), la [couche de données](/fr/legacy/foundations/data/) et le
  [jeu de données](/fr/legacy/foundations/dataset/).
- **[Comprendre](/fr/legacy/product/understand/)** : la collecte des quatre canaux, l'extraction par le modèle et le
  regroupement en thèmes (les nouveaux retours rejoignent les thèmes existants, les thèmes en hausse sont signalés),
  puis une demande par besoin, rapprochée du backlog Plane ; les demandes de type bug reçoivent une gravité (S1 à
  S3), calculée à la lecture (`GET /triage`).
- **[Arbitrer](/fr/legacy/product/prioritize/)** : le calcul RICE, valeur/effort et MoSCoW par le code, et les étapes du modèle
  (Impact, proposition MoSCoW, explication).
- **[Formaliser](/fr/legacy/product/formalize/)** : le brouillon de la story, sa critique INVEST et ses révisions, son
  estimation relative, la validation par le PO et l'envoi dans Plane, vérifiés sur la pile (un seul élément du
  backlog créé dans Plane).
- **L'interface** : le cadre de l'application, le badge du modèle, les Réglages, l'état du système, les six pages
  de la navigation (le tableau de bord, la page [Flux](/fr/legacy/product/flux/) avec tous les retours à côté du backlog
  Plane, Analyse, Demandes, Priorisation et Stories), une page par thème et par demande avec le fil de la chaîne et
  le panneau des preuves, et la fenêtre de l'[assistant](/fr/legacy/product/assistant/).

Ces blocs se lancent aujourd'hui depuis les écrans, par l'API ou en ligne de commande. Un premier parcours complet
de bout en bout, de la collecte à l'élément du backlog dans Plane, est passé sur le modèle local
([la première porte](/fr/legacy/approach/path/#la-première-porte--en-local-seulement-pour-linstant)). Reste à venir le même
parcours sur le modèle cloud.
