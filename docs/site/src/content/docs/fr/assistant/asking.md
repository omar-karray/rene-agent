---
title: "Poser une question à René"
description: "Comment interroger René sur les données et la méthode, ce qu'il lit, et comment une réponse se construit et se vérifie."
sidebar:
  order: 30
---

René répond aux questions sur les retours, les demandes, les thèmes, le plan, les stories et le backlog de Cadenza, et sur le fonctionnement de sa propre méthode et de l'application. Cette page s'adresse à la PO et à toute personne qui veut savoir d'où vient une réponse : comment dire de quoi parle la question, ce que René lit avant de répondre, comment une réponse est vérifiée avant d'être affichée, et ce qu'il fait quand une question est ambiguë. Un **fil** est une conversation ; la fenêtre est décrite sur [La fenêtre de discussion](/fr/assistant/window/).

## La barre de sujet

Au-dessus de la zone de saisie, la **barre de sujet** (« Sujet ») nomme l'unique objet dont parle la conversation : un retour (« Retour »), une demande (« Demande »), un thème (« Thème »), une story (« Story »), un élément du backlog (« Backlog »), un compte (« Compte »), un traitement (« Traitement »), une section du wiki (« Wiki »), une section de la documentation (« Doc ») ou un module du produit (« Module »). René lit le sujet en premier : une question courte comme « pourquoi est-elle à ce rang ? » est donc comprise.

Le sujet suit l'écran et les choix de la PO ; René ne le change jamais. Il change quand la PO ouvre un objet dans le panneau latéral pendant que la conversation tourne, écrit une clé dans un message, cite un objet avec `@`, choisit l'objet à l'écran, ou le retire. Aucune compétence ne le retient ni ne le verrouille.

- Une puce avec la clé et le titre de l'objet montre le sujet. « Ne plus parler de « … » » (sa croix) le retire, même pendant que René répond : le retrait est écrit à la fin de la réponse.
- Quand un objet est ouvert à l'écran (dans le panneau latéral ou sur sa propre page) sans être le sujet, une seconde puce en pointillés le signale « À l'écran ». Un clic en fait le sujet (« Parler de « … », ouvert à l'écran »). Sa croix, « Ne plus envoyer « … » avec vos messages, jusqu'au prochain objet ouvert », empêche René de le recevoir avec les messages, jusqu'à l'ouverture d'un autre objet. Fermer le panneau efface « À l'écran » ; le sujet reste jusqu'à sa croix.
- Sous un message de la PO, « depuis » nomme l'objet qui était ouvert à l'écran à l'envoi.
- Quand le sujet ne peut pas être changé, la barre dit « Le sujet n'a pas pu être changé. »

Les règles du sujet et des autres comportements de chaque tour sont résumées sur [René et vous, sur les mêmes objets](/fr/assistant/working-together/).

## Mentionner un objet

Taper `@` dans la zone de saisie ouvre le **sélecteur** d'objets à citer. Tapez quelques lettres d'un titre ou un numéro après le `@` et la liste se réduit : chaque ligne montre la clé et le titre de l'objet, son type (« Fonctionnalité » ou « Bug » pour une demande) et ses comptes (retours, demandes). C'est le code qui trouve les objets, pas le modèle.

| Touche | Ce qu'elle fait |
|---|---|
| <kbd>↑</kbd> <kbd>↓</kbd> | Parcourir les lignes. |
| <kbd>Entrée</kbd> ou <kbd>Tab</kbd> | Insérer la clé de l'objet à la place du `@…` et en faire le sujet (tout de suite dans une conversation déjà commencée ; dans une nouvelle, à l'envoi du message). |
| <kbd>Échap</kbd> | Fermer la liste jusqu'à ce que ce `@` disparaisse. |

La liste s'appelle « Objets à citer ». Pendant la recherche elle dit « Recherche… », sans résultat « Aucun objet ne correspond. », et si la recherche échoue « La recherche ne répond pas. » Son pied dit « ↑ ↓ pour choisir · Entrée ou Tab pour citer · Échap pour fermer ».

Une clé tapée à la main fonctionne de la même façon : `REQ-<n>` pour une demande, `FB-<n>` un retour, `TH-<n>` un thème, `US-<n>` une story, `CAD-<n>` un élément du backlog, `ACC-<n>` un compte. Un numéro nu comme « #<n> » est cherché par le code dans chaque type ; quand il désigne plusieurs objets, René demande lequel (voir [Quand un nombre est ambigu](#quand-un-nombre-est-ambigu)).

## Les suggestions de départ

Un fil vide affiche « Pour commencer » avec des questions toutes prêtes pour l'écran où se trouve la PO, quatre au plus, celles de l'objet sélectionné en premier. Un clic envoie la question.

| Écran | Suggestions |
|---|---|
| « Tableau de bord » | « Quels sujets ressortent le plus des retours ? », « Quelles demandes sont en tête du classement ? », « Y a-t-il des bugs critiques ? » |
| « Analyse » | « Quels thèmes sont en forte hausse ? », « Que disent les grands comptes ? », « Quels retours ont été signalés comme suspects ? » |
| « Priorisation » | « Pourquoi la première demande est-elle en tête ? », « Quelles sont les cinq premières demandes en RICE ? », « Quels bugs sont classés à part ? » |
| « Stories » | « Rédige une story pour la demande en tête du classement », « Quels retours justifient la demande en tête ? » |
| « Flux » | « Quels sujets ressortent le plus des retours ? », « Y a-t-il des bugs critiques ? » |
| « Réglages » | « Quels sujets ressortent le plus des retours ? », « Quelles demandes sont en tête du classement ? » |
| « État du système » | « Quels sujets ressortent le plus des retours ? », « Y a-t-il des bugs critiques ? » |

Quand un objet est sélectionné, ses suggestions passent en premier. Un retour : « Quels autres retours disent la même chose que … ? ». Une demande : « Pourquoi la demande … est-elle à ce rang ? » et « Rédige une story pour la demande … ». Un thème : « Résume le thème … et ses citations » et « Quels comptes parlent du thème … ? ». Une story : « Où en est la story … ? ». Les `…` remplacent la clé de l'objet.

## Ce que René lit

René ne connaît pas les données par cœur : avant chaque réponse, il appelle des outils qui les lisent. Dans le fil, les appels sont repliés sur une seule ligne, « René consulte les données… · 2 outils » pendant qu'ils tournent et « René a utilisé 2 outils » ensuite (avec le nombre d'appels refusés, s'il y en a). La ligne dépliée liste chaque appel, avec « en cours… » pendant qu'il tourne, ses « Paramètres », son nombre de résultats (« 3 résultats ») avec les objets trouvés en puces (ou « Aucun élément. ») et les « Filtres » avec lesquels il a tourné, pour que l'on voie une période ou un thème repris de la question précédente (par exemple « derniers 30 jours » ou « poussés par René »). Un appel refusé dit « refusé ».

René lit par ces outils. Chaque puce affiche l'étiquette de l'appel, jamais le nom de l'outil ; les étiquettes des outils généraux disent ce qu'ils lisent, d'après leurs paramètres.

| Puce | Ce que René lit |
|---|---|
| « Lecture de fiches » | Des objets par leurs clés, 8 au plus, types mêlés : une demande avec ses totaux et ses comptes, un retour avec ses besoins, un thème avec ses demandes, une story, un élément du backlog, un compte, une section du wiki ou de la documentation, un module. |
| « Classement », « Triage des bugs », « Liste des demandes », « Liste des thèmes », « Liste des retours », « Besoins d'une demande », « Liste des stories », « Liste du backlog », « Liste des comptes clients », « Modules du produit » | Une liste d'un type, filtrée et triée par le code avec son vrai total : le classement (RICE et MoSCoW), le triage des bugs par gravité, les thèmes en hausse, les stories qui attendent la PO, les éléments du backlog que René a poussés, les comptes, les modules. |
| « Comptage des retours », « Comptage des demandes », « Comptage des thèmes »… | Un compte fait par le code, avec les mêmes filtres, éventuellement réparti par un champ. Tout nombre d'une réponse vient d'ici ou d'un total. |
| « Recherche dans les retours », « Recherche dans les demandes », « Recherche dans les thèmes », « Recherche dans le backlog », « Recherche dans le wiki Cadenza », « Recherche dans la documentation de René » | Un sujet dans un corpus : les retours clients (par le sens), les demandes et les thèmes (par les mots du titre), le backlog de Plane, le wiki de Cadenza ou la documentation de René (ce site). |
| « Lecture de la méthode » | La méthode de René telle que le code l'applique : une règle, une formule, des seuils, avec un exemple calculé. |
| « Activité de René » | Ce qui s'est passé dans René sur une période : les traitements (quand, combien de temps, comment ils se sont terminés, ce qu'ils ont produit) et les actions (lots, ajustements du plan, modifications, stories, réglages). |
| « Simulation du classement » | Un « et si » sur le plan : une demande avec un autre Impact, un autre Effort ou un autre MoSCoW, une autre lentille ou un autre horizon. Le code rend la ligne de coupe avant et après et les demandes qui bougent ; rien n'est enregistré. |
| « Brouillon de story » | La story d'une demande ([Rédiger une story dans la discussion](/fr/assistant/stories-from-chat/)). |
| « Fiche du bug » | La fiche d'une demande de bug ([/story](/fr/assistant/skill-story/)). |
| « Proposition de renommage », « Proposition de priorité », « Proposition de fusion », « Proposition de déplacement », « Proposition « Pas une demande » » et les autres propositions | Une modification à décider sur une carte, dans tout tour qui demande un changement ([Les propositions](/fr/assistant/proposals/)). |

En anglais, les mêmes puces s'affichent « Reading items », « Ranking », « Bug triage », « Request list », « Counting feedback », « Feedback search », « Reading the method », « René's activity », « Ranking simulation », « Story draft », etc. Un appel sans étiquette affiche « Lecture des données ».

Deux autres mentions peuvent figurer sous un message. « trouvé par René » marque un objet que René a lu avant de réfléchir, parce que la PO l'a nommé : le modèle part de cette fiche. « Objets possibles » coiffe les puces d'une question posée par le code.

## Comment une réponse se construit et se vérifie

Chaque message suit les mêmes étapes. Le code prépare et aiguille, le modèle lit et écrit, le code vérifie.

1. **Préparer.** Le code lit les objets que la PO a nommés (clés, mentions `@`, le sujet, la sélection à l'écran), note où en sont les propositions et les stories du fil, et ajoute un court résumé de ce qui s'est passé depuis la dernière visite. Il le fait avant tout appel au modèle.
2. **Aiguiller.** Un premier appel, court, l'**aiguilleur** (« read_intent »), lit ce que veut la PO et choisit l'une de cinq intentions. Le code lit le message seul quand une règle suffit, et n'appelle le modèle que sinon. L'aiguilleur ne voit que ce que la PO a tapé et ce que le code a écrit, jamais un texte client.

   | Intention | Ce qui se passe |
   |---|---|
   | `what_if` | La PO suppose un changement du plan (« et si cette demande passait en Must ? »). Le code lance la simulation du classement avec les arguments lus ici ; rien n'est enregistré. |
   | `docs` | La PO demande comment fonctionne René ou la console. Le code cherche dans la documentation avec le message. |
   | `change` | La PO demande un vrai changement. L'agent travaille avec ses outils de proposition ; le code charge la compétence qui convient (une fusion, un déplacement ou une suppression charge « Organiser les demandes » ; une story à rédiger, modifier, laisser de côté ou supprimer charge « Rédiger les stories »), ou ouvre l'analyse guidée pour « analyse FB-<n> ». |
   | `question` | Tout le reste. René lit avec ses outils. Pour une question dont la réponse est le classement lui-même ou le triage des bugs, le code lit d'abord cette liste. |
   | `acknowledge` | La PO dit seulement « ok » ou « merci » après une carte décidée. Le code répond « C'est noté : … » d'après le journal des modifications, sans modèle. |

   Une lecture incertaine va à l'agent, jamais à une erreur.
3. **Lire.** René appelle des outils, un par tour de lecture, **4 tours au plus** par message. Un appel invalide est retenté une fois. Quand les tours sont épuisés, il écrit la réponse avec ce qu'il a trouvé.
4. **Répondre.** Un appel distinct écrit la réponse en français, dans une structure fixe, et cite par clé les objets utilisés. Quand les outils ont fait une carte de proposition, le code écrit la première phrase (« Je vous propose de … ») ; le modèle dit seulement pourquoi, et un texte qui nie la carte ou la propose de nouveau est refusé. Le texte s'affiche en continu comme un brouillon marqué « Vérification… ».
5. **Vérifier.** Le code vérifie la réponse avant que la PO la lise : chaque objet cité a bien été lu, chaque chiffre vient d'un résultat d'outil ou d'un total (René ne compte ni ne calcule de tête), une clé n'est pas liée à un autre objet, une story rédigée n'est pas récrite, et René ne dit pas avoir changé ce qu'aucun outil n'a changé. Un lien vers un objet non lu est retiré (« 1 lien retiré (objet non lu) »).
6. **Un seul nouvel essai.** Si la vérification échoue, les raisons sont renvoyées au modèle pour un nouvel essai : « La première version n'a pas passé la vérification : René la corrige. »
7. **Le repli du code.** Si le second essai échoue aussi, la PO reçoit un repli écrit par le code : « René n'a pas pu vérifier sa réponse : ses chiffres ou ses références ne venaient pas des données. Voici ce que les outils ont rendu. », suivi de ce que les outils ont rendu (« Ce que l'outil a rendu », « Ce que les 3 outils ont rendu »). Quand le problème est la question elle-même, le code demande plutôt ce que la PO cherche : « René n'a pas pu vérifier sa réponse : il vous demande plutôt ce que vous cherchez. »

<figure class="diagram">

```mermaid
sequenceDiagram
  accTitle: Un tour de la discussion
  accDescr: La PO envoie un message. Le code prépare le contexte. L'aiguilleur lit l'intention et envoie le tour vers une simulation, une recherche dans la documentation, une confirmation, l'analyse guidée ou l'agent. L'agent lit avec des outils, 4 tours au plus, puis écrit la réponse, après la phrase du code qui ouvre une proposition. Le code la vérifie ; si elle échoue, René réessaie une fois, et si elle échoue encore le code montre les résultats des outils.
  participant PO
  participant Code
  participant Router as Aiguilleur (read_intent)
  participant Rene as René (modèle)
  participant Tools as Outils
  PO->>Code: message
  Code->>Code: préparer : objets nommés, écran, résumé
  Code->>Router: que veut la PO
  Router-->>Code: what_if, docs, change, question ou acknowledge
  alt what_if, docs ou acknowledge
    Code->>Tools: simulation, recherche ou journal
  else change ou question
    loop 4 tours au plus
      Code->>Rene: contexte et outils
      Rene->>Tools: lire
      Tools-->>Rene: résultats calculés par le code
    end
  end
  Code->>PO: Je vous propose de ... si une carte a été faite
  Rene->>Code: réponse avec ses références
  Code->>Code: vérifier chiffres et références
  alt la vérification échoue
    Code->>Rene: raisons, un seul nouvel essai
    Rene->>Code: seconde réponse
  end
  Code->>PO: réponse vérifiée, ou le repli
```

<figcaption>Le modèle lit et écrit ; le code prépare le contexte, aiguille le tour et décide si la réponse peut être montrée.</figcaption>
</figure>

**Les preuves.** Chaque réponse se termine par « Sources (n) » : une puce par objet cité, groupées par type, chacune ouvrant l'objet (un retour, une demande, un thème ou une story dans le panneau latéral, un élément du backlog dans Plane, un traitement dans la console, une section du wiki ou de la documentation dans un nouvel onglet). Une référence à un compte n'a pas de page à elle et le dit. L'infobulle d'une puce nomme l'action, par exemple « Ouvrir la demande REQ-<n> : ce que le classement range ».

## Questions de méthode

René répond aux questions sur sa façon de travailler à partir de deux sources : le catalogue de méthode (`get_method`), qui contient les règles telles que le code les applique avec un exemple calculé, et cette documentation (`search` sur le corpus de la documentation), qui contient les écrans, les boutons et les raisons. Pour un seuil ou une formule, il lit d'abord le catalogue. Il cherche d'abord en français, et en anglais seulement quand le français ne trouve rien : une question en français trouve donc la page que lit la PO. Une question sur le fonctionnement de l'application ou de la console (un bouton, une action) va à la documentation, jamais au catalogue de méthode. Le catalogue généré est sur [Référence de la méthode](/fr/method/reference/).

## Quand un nombre est ambigu

Un numéro nu peut désigner plusieurs objets : « #<n> » peut être un retour et une demande. René ne devine pas. Le code cherche le numéro dans chaque type et, quand le fil, le sujet et l'écran ne tranchent pas, pose la question sans appeler le modèle : « Le numéro <n> désigne plusieurs objets : [FB-<n>] (le retour) ou [REQ-<n>] (la demande) ? Écrivez la clé pour que je lise le bon. » Les candidats sont des puces que la PO peut ouvrir. Quand la PO dit « l'autre » et qu'aucun objet unique n'est visé, René pose la question de la même façon, ou, sans rien à désigner, « De quel autre objet parlez-vous ? Rien dans notre conversation ne le désigne encore : écrivez sa clé ou sélectionnez-le à l'écran. » Un numéro qui ne désigne rien est dit comme tel.

## Le budget de la conversation

Chaque appel au modèle contient une quantité de texte bornée, pour qu'une longue conversation reste rapide et fiable : environ 1 200 jetons d'historique (les plus anciens échanges sont écartés, les plus récents gardés), 400 pour l'ensemble de travail du sujet, 4 000 pour les résultats d'outils du tour (le plus récent en entier, les plus anciens abrégés à leurs chiffres, puis à leurs clés) et 8 000 au total. Le compteur sous la saisie (« 1,8 k jetons ») montre les jetons de la dernière réponse, avec un anneau qui se remplit à mesure que la fenêtre de contexte du modèle se remplit ; son infobulle donne la fenêtre utilisée et sa taille avec un pourcentage. Quand l'anneau est presque plein, ouvrez une nouvelle conversation (« Nouvelle conversation ») pour repartir d'un contexte vide. Les jetons sont comptés par le fournisseur du modèle, jamais estimés.

## À lire aussi

- [La fenêtre de discussion](/fr/assistant/window/) : tailles, historique, avis et clavier.
- [Les propositions](/fr/assistant/proposals/) : les modifications que René suggère.
- [Rédiger une story dans la discussion](/fr/assistant/stories-from-chat/) : demander une story.
- [Ce que René peut et ne peut pas faire](/fr/assistant/limits/) : lectures et écritures, tours, texte non fiable.
- [Référence de la méthode](/fr/method/reference/) : les règles que René lit avec `get_method`.
- [Le graphe de l'assistant](/fr/core/assistant/) : comment un tour est construit.
