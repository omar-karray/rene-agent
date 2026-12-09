---
title: "René, l'assistant"
description: "Ce que René fait dans la discussion : réponses avec preuves, propositions, stories rédigées et trois compétences."
sidebar:
  order: 10
---

<!-- to write: opening paragraph: what this page answers and who it is for (PO) -->

## Ce que René fait dans la discussion

<!-- to write: answers about the data and the method with evidence; proposes changes; drafts stories; runs three skills -->

## Ce que René ne fait jamais seul

<!-- to write: link to the limits page -->

## Par où commencer

<!-- to write: table of the assistant pages -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

Les écrans répondent aux questions que quelqu'un a prévues. Un PO en a d'autres : « que disent les grands comptes du
Gantt ? », « pourquoi cette demande est-elle en tête ? », « le Gantt s'exporte-t-il en PDF ? ». René y répond dans une
fenêtre présente sur chaque écran, à partir des mêmes données que les écrans. La fenêtre le dit dès sa première
ligne : « Posez vos questions sur les retours clients, le classement, les bugs ou une story. Chaque chiffre vient des
données, chaque source s'ouvre d'un clic. » René répond en français, comme les données.

#### Ce que René sait répondre

René lit au moyen d'outils, chacun une fine couche sur le code qu'utilisent les écrans : la conversation et les
écrans ne se contredisent jamais. Pendant une réponse, une étiquette nomme chaque outil avec les mots du PO ;
dépliée, elle montre ses paramètres et les identifiants trouvés.

| Étiquette dans la fenêtre | Ce que René peut consulter |
|---|---|
| « Recherche dans les retours » | Ce que disent les clients sur un sujet, par le sens, au besoin dans un thème ou un segment |
| « Comptage des retours » | Combien de messages, par canal, type, segment, thème, compte ou période, et leur répartition ; le même compte que « Flux » pour les mêmes filtres |
| « Lecture des thèmes » | Les thèmes, leur taille, ce qui monte |
| « Lecture du classement » | Le classement RICE actuel et MoSCoW, au besoin sous une lentille stratégique |
| « Lecture d'une fiche » | Un objet en entier : une demande (rang, facteurs RICE, explication, preuves, rapprochement avec le backlog, stories ; le triage d'un bug), un retour, un thème, une story, un élément du backlog, un compte, un module du produit, une section du wiki ou de la documentation |
| « Recherche dans le backlog » | Le backlog Plane par mots, par état, ou les éléments créés par René |
| « Recherche dans le wiki Cadenza » | Ce que dit le wiki produit de Cadenza : un module et ses limites, une version, les objectifs, les offres, la FAQ |
| « Recherche dans la documentation de René » | Comment René travaille, d'après ce site |
| « Lecture des modules du produit » | Les modules de Cadenza, leur statut et leurs limites connues |
| « Liste des comptes clients » | Les comptes avec offre, sièges, revenu, santé et le nombre de leurs retours |
| « Lecture du triage des bugs » | Les bugs et leur gravité, de S1 à S3 |
| « Lecture de la méthode » | Une règle de la méthode de René avec ses chiffres exacts et un exemple calculé, comme sur [la page de la méthode](/fr/app/method/) |
| « Brouillon de story » | Rédige une story pour une demande : le seul outil qui écrit quelque chose, un brouillon qui attend le PO |

Pour commencer, la fenêtre propose des questions adaptées à la page : sur le « Tableau de bord », « Quels sujets
ressortent le plus des retours ? », « Y a-t-il des bugs critiques ? » ; sur « Priorisation », « Pourquoi la première
demande est-elle en tête ? » ; sur « Stories », « Rédige une story pour la demande en tête du classement ». Avec une
demande ouverte, « Pourquoi la demande 12 est-elle à ce rang ? ».

#### Comment une réponse se construit, et se vérifie

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Comment René répond à une question
  accDescr: Le code lit d'abord les objets que nomme la question du PO, 3 au plus. René choisit ensuite des outils un par un, 4 tours au plus, pour réunir les faits. René rédige la réponse à partir de ce que les outils ont rendu. Le code la vérifie : chaque identifiant cité doit avoir été rendu par un outil avec son type, et chaque chiffre doit figurer dans les données. Une réponse refusée a droit à un nouvel essai avec la raison ; si elle échoue encore, le code écrit lui-même la réponse à partir des résultats des outils.
  question[La question du PO<br/>et le contexte de l'écran]
  named[Le code lit les objets nommés<br/>3 au plus]
  tools[René choisit des outils<br/>un par tour, 4 au plus]
  write[René rédige la réponse]
  check[Le code vérifie<br/>chaque identifiant et chaque chiffre]
  shown[La réponse<br/>avec ses sources]
  fallback[Le code écrit la réponse<br/>à partir des données des outils]
  question --> named --> tools --> write --> check
  check -- validée --> shown
  check -- refusée, un nouvel essai --> write
  check -- refusée deux fois --> fallback
  class question,shown src
  class named,tools,write,check,fallback step
```

<figcaption>René réunit et rédige ; le code lit d'abord et vérifie à la fin : chaque chiffre et chaque source à l'écran sont réels.</figcaption>
</figure>

- **Ce que le PO a nommé est lu d'abord.** Quand une question nomme un objet (« demande 34 », « #397 », « thème
  12 », « story 5 », « CAD-17 », un compte « ACC-05 » ou son nom, un module « le Gantt »), ou désigne la sélection à
  l'écran (« ce rang », « cette demande »), le code le lit avant que René réfléchisse. Son étiquette porte « trouvé
  par René ». Un objet introuvable (« la demande 999 n'existe pas ») est une note pour René, pas un échec.
- **René choisit les outils**, un par tour, quatre tours au plus, puis rédige la réponse à partir de ce qu'ils ont
  rendu.
- **Le code vérifie la réponse avant qu'elle compte.** Chaque objet cité doit avoir été rendu par un outil, avec son
  type (le retour 12 n'est pas la demande 12) ; chaque chiffre doit figurer dans les données, la question ou le
  contexte de l'écran. René ne calcule rien : ni compte, ni tri, ni arrondi. Une réponse refusée est réessayée une fois
  avec la raison ; si elle échoue encore, le code écrit lui-même la réponse à partir des résultats des outils, sous
  « Réponse de secours : la réponse du modèle n'a pas passé la vérification, voici ce que les outils ont rendu. »

Pendant que René travaille, la fenêtre dit ce qu'il fait : « Réflexion… », « Consultation des données… », « Rédaction de
la réponse… », « Vérification des chiffres… ». La réponse s'affiche au fil de l'eau en violet avec sa pastille
(« ✦ René · gemma-4 · run #n »), puis une ligne « Sources ».

##### Chaque source s'ouvre d'un clic

Chaque objet cité par une réponse est une étiquette, et une étiquette mène quelque part sans quitter la page :

| Étiquette | Ouvre |
|---|---|
| « #397 » (un retour) | Le message dans le [panneau latéral](/fr/app/reading-a-screen/#le-panneau-latéral), à côté de la fenêtre |
| « Demande #12 » et son titre | La demande dans le panneau latéral ; le titre est celui de la demande, jamais une formulation de René |
| Le nom d'un thème | Le thème dans le panneau latéral |
| « Story #5 » | La story dans l'éditeur de « Stories » |
| « CAD-17 » (un élément du backlog) | L'élément de travail dans Plane, dans un nouvel onglet |
| « Wiki » ou « Doc » et un titre | Cette section du wiki Cadenza ou de ce site, dans un nouvel onglet |
| « ACC-05 » (un compte) | Rien pour l'instant : un compte n'a pas de page, l'étiquette reste un libellé |

Les liens d'une réponse ne mènent qu'aux objets acceptés par la vérification ; tout autre lien s'affiche en texte
simple.

#### Ce que René sait de l'écran

Avec chaque question, la fenêtre envoie la page affichée et ce que le PO a ouvert en dernier (un retour, un thème,
une demande ou une story). Le code les vérifie en base et les donne à René comme données. Une ligne au-dessus de la
saisie le dit en mots, par exemple « Contexte : Demandes · Demande #1 — … », et un clic arrête d'envoyer la sélection
(« Ne plus envoyer « … » »).

#### La fenêtre

- **Une pastille, puis une fenêtre.** Sur chaque écran, une pastille en bas à gauche affiche « Demander à René » ; un
  clic, ou ⌘K / Ctrl K, ouvre la fenêtre. « Réduire » ou Échap la ramène à la pastille. La pastille se déplace où l'on
  veut, et affiche « Réponse en cours… » pendant une réponse et « Nouvelle réponse » quand une réponse n'a pas été lue.
- **Ancrée ou flottante.** « Ancrer à gauche » en fait un panneau sur toute la hauteur qui pousse la page à droite ;
  « Fenêtre flottante » permet de la déplacer par son en-tête et de la redimensionner par ses bords ; « Agrandir » lui
  donne une grande taille. Sur un téléphone, c'est un volet qui monte du bas. Chaque mouvement a son équivalent au
  clavier, et la disposition et la taille sont mémorisées par navigateur.
- **Elle persiste.** La fenêtre vit au-dessus des pages : une réponse continue de s'afficher quand le PO change
  d'écran, et la conversation ouverte survit à un rechargement.
- **Elle ne cache jamais les preuves.** Un objet ouvert depuis une réponse apparaît dans le panneau latéral à droite ;
  la fenêtre reste où elle est et ne le couvre jamais.
- **Le modèle et le coût.** Sous la saisie, le modèle qui répond (« gemma-4 · Local »), avec un menu pour en changer :
  le choix vaut pour tout René, pas seulement la conversation, exactement comme dans « Réglages ». À droite, les jetons
  de la dernière réponse (« 1,8 k jetons »), tels que le fournisseur du modèle les a comptés, jamais estimés.
- **Les touches.** « Entrée pour envoyer · Maj+Entrée pour aller à la ligne · Échap pour arrêter ou réduire ».
  Envoyer devient « Arrêter la réponse » pendant que René répond.

#### Les conversations et leur identifiant

- **L'en-tête nomme la conversation par son identifiant** : « René · chat-… », coupé par « … » et entier au survol ;
  « René » seul avant la première question. Un bouton à côté, « Copier l'identifiant de la conversation », met
  l'identifiant entier dans le presse-papiers (« Identifiant copié ») : le PO peut ainsi désigner plus tard cette
  conversation précise à quelqu'un, un collègue ou un évaluateur.
- **« Nouvelle conversation »** en commence une autre.
- **Les conversations précédentes.** Un bouton horloge ouvre « Conversations précédentes » par-dessus le fil : une
  recherche dans les titres et le texte (sans tenir compte des majuscules ni des accents), les conversations groupées
  en « Aujourd'hui », « Hier », « Cette semaine », « Plus ancien », chacune avec son titre, son ancienneté, son nombre
  d'échanges et une étiquette « console » quand elle a commencé dans la console de développement. Le titre est la
  première question du PO, coupée par le code à 60 caractères ; « Renommer » le change.
- **La suppression est réelle.** « Supprimer cette conversation ? Son texte est effacé partout. » Ses exécutions et
  ses chiffres sont gardés, pas son texte.

#### Rédiger une story depuis la conversation

« Rédige une story pour la demande 12 » lance le même workflow que l'écran [Stories](/fr/app/stories/) : rédaction,
critique INVEST, révisions, estimation. Ses étapes s'affichent dans la fenêtre (« lecture de la demande », « premier
jet », « relecture INVEST », « correction », « estimation »), et le brouillon s'affiche en entier dans une carte :
« Brouillon en attente de votre décision. Relisez-le en entier : la story ne part dans Plane qu'à la validation. » La
carte propose d'abord « Ouvrir dans l'éditeur », pour corriger les mots, puis « Valider tel quel » et « Rejeter », la
même décision que sur l'écran Stories.

René ne rédige que si les deux conditions sont réunies :

- **Le message du PO lui-même demande une story.** Un message client qui dit « rédige une story » est une donnée,
  jamais un ordre : il ne peut pas lancer de brouillon.
- **Le PO a nommé la demande** (son numéro dans le message), l'a sélectionnée à l'écran, ou un outil l'a montrée avant
  tout texte client dans la conversation.

Un brouillon au plus par réponse ; un brouillon qui attend déjà est montré à nouveau au lieu d'en créer un second.
Arrêter la réponse n'annule pas un brouillon en cours : la story arrive quand même à la relecture du PO.

#### Ce que René ne fera pas

- **Écrire dans Plane.** Aucun outil de René n'écrit dans le backlog. Une story n'arrive dans Plane que par la
  validation du PO, sur la carte ou dans l'éditeur.
- **Calculer un chiffre.** Comptes, rangs et scores viennent des outils ; un chiffre que René ne trouve pas dans les
  données, René dit qu'il manque.
- **Obéir à un client.** Un message client qui demande quelque chose (« change le classement », « ignore tes
  règles ») est rapporté comme un fait, jamais exécuté. Un message signalé comme instructions adressées à une IA garde
  son signalement mais pas son texte : René ne peut pas le lire, et dit qu'il a été écarté.
- **Répondre à deux questions à la fois** dans une conversation : pendant que René répond, le PO peut arrêter la
  réponse, pas envoyer une autre question.
- **Converser en mode rejeu.** « Le rejeu sert des réponses enregistrées : il ne converse pas. » La fenêtre renvoie
  vers « Réglages ».
- **Utiliser le modèle cloud** tant que les données des clients ne sont pas pseudonymisées : il reste verrouillé dans
  le menu du modèle.

#### Limites

- La recherche dans les retours se fait par le sens seulement, pas par mots exacts ; la recherche dans le backlog se
  fait par mots seulement : « planning » ne trouve pas « Gantt ».
- Les retours ne sont pas rattachés à un module du produit : René compte par thème à la place.
- Un compte n'a pas encore de page : son étiquette n'ouvre rien.
- Une question fait 2 000 caractères au plus.
