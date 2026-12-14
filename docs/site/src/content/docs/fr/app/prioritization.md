---
title: "Priorisation"
description: "Comment lire le plan : la barre d'outils, l'en-tête de capacité, le tableau et les cartes, les vues des fonctionnalités et des bugs, les colonnes de score, les alertes et la raison de chaque rang."
sidebar:
  order: 100
---

« Priorisation » répond à une question : dans quel ordre construit-on ? Cette page s'adresse à la PO. Elle explique comment lire le plan sur `/priorisation` : la barre d'outils, l'en-tête de capacité, le tableau et les cartes, les vues des fonctionnalités et des bugs, chaque colonne, les alertes et la raison de chaque rang. Modifier quelque chose (une lentille, un scénario, une épingle, une correction) se passe dans [Ajuster le plan](/fr/app/adjusting-the-plan/) ; les formules sont dans [Le score RICE](/fr/method/rice/) et [Le plan : horizon, MoSCoW, réserve](/fr/method/plan/).

Une **demande** est une fonctionnalité ou un bug que réclament un ou plusieurs besoins. Le **plan** est la liste ordonnée des fonctionnalités de l'**horizon**, plus les bugs dans leur réserve. L'**horizon** est le nombre de sprints que le plan remplit.

<img src="/screens/fr/light/prioritization.png" alt="L'écran Priorisation : la carte de l'horizon avec la ligne du prochain sprint, puis les fonctionnalités et, en dessous, les bugs." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/fr/dark/prioritization.png" alt="L'écran Priorisation : la carte de l'horizon avec la ligne du prochain sprint, puis les fonctionnalités et, en dessous, les bugs." class="light:sl-hidden" loading="lazy" />

## Ce qu'est le plan

Le plan met chaque demande de fonctionnalité dans un ordre et dit lesquelles tiennent dans l'horizon. Un cadre unique le montre en trois vues : les fonctionnalités, dans l'ordre du plan, les bugs, triés par gravité dans leur propre réserve, et les demandes que le plan ne peut pas encore placer. Un bug n'entre jamais dans le classement des fonctionnalités.

René et le code se partagent le travail. René juge ce qu'une PO discuterait, une fois par run : un niveau d'**Impact** pour chaque fonctionnalité, une taille en T-shirt quand aucune story ne l'estime, et une proposition MoSCoW. Le code calcule tout le reste à partir des retours eux-mêmes : le **Reach** (comptes distincts, jamais des messages), la **Confiance**, l'**Effort** en points, le **RICE** (Reach × Impact × Confiance ÷ Effort), l'ordre, et ce qui tient dans la capacité. Un modèle ne compte, ne trie ni ne calcule jamais, donc les mêmes entrées donnent toujours le même plan. Quand la PO change une entrée, le code recalcule le plan sans appel au modèle.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Comment le plan est fait
  accDescr: Les jugements de René sur l'Impact, la taille et le plafond MoSCoW alimentent le calcul. Le code calcule le score RICE de chaque fonctionnalité, la place dans une catégorie MoSCoW selon la capacité, ordonne le plan avec MoSCoW d'abord et RICE à l'intérieur de chaque catégorie, remplit l'horizon et trace la ligne du prochain sprint.
  judge[Jugements de René<br/>Impact, taille, plafond MoSCoW]
  rice[Calculer le RICE]
  moscow[Placer dans une catégorie MoSCoW]
  order[Ordonner le plan]
  fill[Remplir l'horizon]
  line[Tracer la ligne du prochain sprint]
  judge --> rice --> moscow --> order --> fill --> line
  class judge src
  class rice,moscow,order,fill,line step
```

<figcaption>Les jugements de René sont des entrées ; chaque étape qui suit est calculée par le code.</figcaption>
</figure>

## La barre d'outils

L'en-tête de la page dit « Priorisation ». Dessous, une ligne d'outils porte les réglages du plan à gauche et le run à droite (sur une fenêtre étroite, le run passe sur une seconde ligne).

- **« Lentille stratégique »** (« Lentille » à côté du menu) : « Aucune (un compte = 1) » ou l'une des lentilles de la stratégie, qui pondère Reach par segment de client. [Ajuster le plan](/fr/app/adjusting-the-plan/) l'explique.
- **« Horizon »** : le nombre de sprints que le plan remplit. Le premier choix est celui de la stratégie, marqué « (réglage) » ; tout autre nombre est un essai, jamais enregistré.
- **« ? »** (« Comment le plan se lit ») : une bulle qui dit, en une phrase chacun, ce que changent la lentille, l'horizon et la ligne du prochain sprint, puis ce que contiennent les vues des fonctionnalités et des bugs.
- **L'état du run.** Au repos : la puce de provenance de René, le jour du dernier run et, quand des demandes ont été jugées avant les derniers retours, un compte tel que « 13 à revoir ». Ce compte est un filtre : il ne garde que ces demandes (« N'afficher que les demandes à revoir »), et un second clic ramène tout le plan (« Afficher tout le plan »). Son texte au survol dit « Évaluations : RUN-<n>, date ». Avant tout run, il dit « Aucune priorisation encore ». Pendant qu'un run travaille, la marque de René s'anime, l'étape en cours est nommée en violet avec sa progression (« 3 / 6 ») et le temps écoulé. À la fin, il dit « Classement mis à jour » avec la clé du run, ou « Échec : le plan d'avant reste en place ». « Détails » ouvre le panneau d'avancement ([Lancer la priorisation](#lancer-la-priorisation)).
- **« Relancer la priorisation »** : demande à René de juger à nouveau.

La légende de tout le produit s'applique : ce que René a jugé ou écrit est en violet, ce que le code a calculé est neutre, ce que la PO a fixé porte la marque de la PO ([Lire un écran](/fr/app/reading-a-screen/), [Vos modifications et celles de René](/fr/app/your-edits/)). Quand le plan est vide avant le premier run, le cadre le dit et propose le bouton du run.

## L'en-tête de capacité

La première ligne du cadre du plan énonce l'horizon en une phrase calculée : « Horizon : 3 sprints · 120 points · 24 réservés aux bugs · 96 pour les fonctionnalités ». Dans les données de démonstration, l'horizon est de 3 sprints de 40 points : 120 points au total, dont 20 % (24 points) gardés pour les bugs et 96 points de **capacité pour les fonctionnalités**. À droite, l'en-tête dit ce qui est engagé : « 96 points engagés sur 96 pour les fonctionnalités » (abrégé en « 96 / 96 engagés » sur un tableau plus étroit, et omis sur un tableau très étroit).

Sous la phrase, une barre (« Capacité de l'horizon ») montre la capacité en segments, chacun avec ses points dans le texte au survol et la légende : « Must : 53 points », « Should : 20 points », « Could : 23 points », « Libre » (vide, creux) et « Réserve bugs » (hachuré). Un trait vertical marque la **ligne du prochain sprint** avec son étiquette, « Prochain sprint : 32 points ». Le prochain sprint compte 32 points parce qu'un sprint de 40 points en garde 20 % pour les bugs.

Quand la PO essaie un autre nombre de sprints, ou lance un scénario, l'en-tête est redessiné à partir du plan d'essai, avec la phrase « Horizon d'essai : … » et un contour en pointillés, et rien n'est enregistré ([Ajuster le plan](/fr/app/adjusting-the-plan/#essayer-un-autre-nombre-de-sprints)).

## Fonctionnalités et bugs

Le plan tient dans un cadre qui occupe la hauteur restante sous la barre d'outils et défile à l'intérieur, son en-tête restant visible. Sous l'en-tête de capacité, une **barre de vues** (« Vue du plan ») bascule entre trois vues, chacune avec son compte : « Fonctionnalités », « Bugs » (avec son compte S1 quand des bugs S1 attendent, par exemple « Bugs · 18 · 11 S1 ») et « Non classées ». À droite de la barre, le tri est énoncé, « Triées par le plan : MoSCoW, puis RICE », et un sélecteur « Affichage du plan » choisit le corps : « Tableau » (par défaut) ou « Cartes ». Le navigateur retient ce choix. Changer de vue ou de corps garde un panneau latéral ouvert et un scénario en cours. Pendant qu'un [scénario](/fr/app/adjusting-the-plan/) tourne, le cadre est en pointillés, comme la bannière de la simulation.

### Le tableau

La vue « Fonctionnalités » liste les demandes de fonctionnalité dans l'ordre du plan. Son texte d'aide dit : « Dans l'ordre du plan : MoSCoW d'abord, RICE à l'intérieur de chaque catégorie. Le rang RICE reste en colonne. Les demandes épinglées au prochain sprint passent en tête. » Chaque catégorie s'ouvre sur une ligne d'en-tête qui la nomme, avec ses points et son budget :

| Catégorie | En-tête | Sens |
|---|---|---|
| « Must » | « Must » et ses points | Indispensable dans l'horizon |
| « Should » | « Should » et ses points | Important, après les Must |
| « Could » | « Could » et ses points | Souhaitable, après les Should |
| « Pas cet horizon » | « Au-delà de la capacité de l'horizon, ou proposées en Won't : à revoir au prochain horizon. » | Ne tient pas dans l'horizon, ou René a proposé Won't |

« Pas cet horizon » et « Non classées » sont des groupes repliés : un clic sur leur en-tête (« Afficher » / « Replier ») les ouvre ou les replie, et le navigateur retient ceux qui sont repliés. La règle des catégories est cumulative : les Must prennent au plus 60 % de la capacité des fonctionnalités, les Must et les Should ensemble au plus 80 %, les trois au plus 100 % ; ce qui ne tient pas va dans « Pas cet horizon ». Un Must qui ne tient pas est rétrogradé, et la raison est gardée ([Les colonnes](#les-colonnes), [Pourquoi ce rang](#pourquoi-ce-rang)). Dans les données de démonstration, 6 fonctionnalités sont Must (53 points sur 57,6 permis), 3 sont Should et 3 sont Could, et les 43 autres sont « Pas cet horizon ».

Une ligne en pointillés, « Ligne du prochain sprint · 32 points au-dessus », coupe la liste après la dernière demande qui tient dans le prochain sprint ; les demandes au-dessus portent le badge « Prochain sprint ». Le code ne met jamais une demande « Pas cet horizon » au-dessus. Quand des demandes épinglées au-dessus de la ligne dépassent les points du sprint, le cadre dit « 41 points épinglés pour 32 de capacité : toutes les demandes épinglées restent dans le prochain sprint. » (les nombres varient).

Au survol ou au focus clavier, une ligne montre deux actions : « Pourquoi ce rang ? » (ouvre [l'explication](#pourquoi-ce-rang)) et « Demander à René » (écrit « Pourquoi … est 1re ? » dans la conversation de René, à envoyer). Un point violet avant un titre signale un changement de René qui attend la PO dans la conversation : « René propose : … », avec « La carte attend dans la conversation. » et « Ouvrir la carte ». Pendant qu'une analyse ou une priorisation travaille, la cellule Impact d'une demande que René juge montre son étape ([René au travail](/fr/app/rene-at-work/)).

Le tableau ne défile jamais sur le côté : il retire des colonnes à mesure qu'il se rétrécit (voir [Les colonnes](#les-colonnes)).

### Les cartes

« Cartes » montre le même plan en trois colonnes le long du temps, chaque carte étant une demande dans les mêmes mots qu'une ligne du tableau (sa place, sa clé, son RICE, son titre, puis ses éléments tels que « 3 comptes · Massif · forte · 5 pts stories », puis son étiquette MoSCoW, son élément du backlog, ses stories et son mouvement) :

- **« Prochain sprint »** : ce qui est au-dessus de la ligne du code, avec la capacité du sprint dans son en-tête (« capacité 32 points »).
- **« Ensuite »** : le reste de l'horizon, dans l'ordre du plan (« sprints 2 et 3 » dans les données de démonstration) : Must, puis Should, puis Could.
- **« Pas cet horizon »** : au-delà de la capacité, ou proposées en Won't ; la colonne se replie, et ses cartes sont compactes.

Au pied des deux premières colonnes, une bande dit « Réserve bugs · 20 % par sprint » (la part est celle de la stratégie) ; dans « Prochain sprint », elle dit aussi « 11 S1 à traiter maintenant » (le nombre varie) et « Voir les bugs » ouvre la vue des bugs.

Le rang est calculé par le code : une carte ne se range pas à la main. **Une carte glissée vers une autre colonne** ouvre le scénario avec le seul changement que cette colonne veut dire, et rien n'est enregistré : sur « Prochain sprint », l'épingle ; de là vers « Ensuite », l'épingle retirée ; sur « Pas cet horizon », le plafond Won't ; de là vers « Ensuite », le plafond propre à René. Une note au-dessus de la colonne dit ce que le dépôt propose (« Déposer : proposer « Mettre dans le prochain sprint » »). La carte va où l'aperçu du code la met et laisse un fantôme, « REQ-<n> était ici · n° 4 », jusqu'à ce que la PO applique ou abandonne la simulation ([Ajuster le plan](/fr/app/adjusting-the-plan/)). Une carte déposée dans sa propre colonne revient à sa place avec « Le rang est calculé par le code : déposez la carte dans une autre colonne pour proposer un changement. » Un dépôt qui ne change rien dit « Ce dépôt ne changerait rien au plan : la carte revient à sa place. » Au clavier : <kbd>Espace</kbd> soulève une carte, les flèches gauche et droite la portent d'une colonne à l'autre, <kbd>Espace</kbd> ou <kbd>Entrée</kbd> la dépose et <kbd>Échap</kbd> la remet à sa place ; <kbd>Entrée</kbd> sur une carte au repos ouvre sa demande.

### Les bugs

La vue « Bugs » liste les bugs par gravité, dans la réserve : « Triés par gravité, dans la réserve. Un bug n'est jamais classé avec les fonctionnalités. » Une bannière compte les bugs S1, « 11 bugs S1 à traiter maintenant » (le nombre varie). Aucune ligne ne coupe la liste, car les bugs ne portent pas de points. Dans le tableau, les colonnes sont « Gravité » (le badge ; la gravité propre à la PO porte une marque de personne), la clé, le titre, « Comptes », « Dernier » (le dernier signalement), « Statut » (« à trier », « à corriger » ou « ne sera pas corrigé ») et « Fiche » (où en est la fiche du bug). Au survol, « Rédiger la fiche » écrit « Rédige la fiche du bug REQ-<n>. » dans la conversation de René, à envoyer, et « Demander à René » pose une question sur la ligne. Un groupe replié, « Sortis de la voie » (« corrigés dans Plane, ou « ne sera pas corrigé » »), contient les bugs sortis de la réserve. Dans le corps en cartes, les bugs sont des cartes en trois colonnes, S1, S2 et S3 (« À traiter maintenant, quoi que tienne la réserve. », « Dans la réserve, par comptes touchés. », « Dans la réserve, après les S2. ») ; ils ne se glissent pas. Sans bug, la vue dit « Aucun bug en triage. » La fiche, son trajet jusqu'à Plane et les décisions de la PO sont dans [Bugs et fiches de bug](/fr/app/bugs/) ; [Demandes](/fr/app/requests/#bugs-et-gravité) explique les gravités.

### Non classées

« Non classées » liste les demandes que le plan ne peut pas encore placer (« Les demandes que le plan ne peut pas encore placer, et pourquoi. »), chacune avec sa raison : « Aucun retour d'un compte client identifié : Reach ne peut rien compter », « Pas encore évaluée par René : relancez la priorisation » ou « L'évaluation de René a échoué deux fois au dernier passage ». Cette vue est un tableau dans les deux corps. Quand le plan est vide, elle dit « Aucune fonctionnalité dans le plan pour l'instant. » Quand le plan ne se charge pas, le cadre dit « Le plan n'a pas pu être chargé. » avec « Rien n'est perdu : le dernier plan reste enregistré. » et « Réessayer ».

## Les colonnes

Le tableau des fonctionnalités a une ligne par demande et ces colonnes, de gauche à droite. À pleine largeur toutes les colonnes s'affichent ; sous environ 980 px de tableau, « Rang RICE » et « Confiance » s'effacent, et sous environ 760 px il ne reste que la place, la demande, « RICE », « Effort » et « Depuis » (ce que le panneau de la demande montre de toute façon est à un clic).

| Colonne | Ce qu'elle montre | Qui la calcule |
|---|---|---|
| « N° » | La place dans le plan | Le code |
| (clé) | La clé de la demande, sans en-tête | Le code |
| « Demande » | Le titre (il ouvre la demande dans le [panneau latéral](/fr/app/side-panel/)), puis des badges : « Prochain sprint », « au backlog : CAD-<n> » quand elle est rapprochée d'un élément, « signal isolé » quand aucun thème ne la contient, « Évaluée avant les derniers retours » pour un jugement périmé, et les alertes | René écrit le titre ; le code le reste |
| « Rang RICE » | Le rang selon le seul score RICE, sans MoSCoW | Le code |
| « RICE » | Le score, à deux décimales | Le code |
| « Reach » | Les comptes distincts qui expriment le besoin (« 7 comptes ») ; une seconde ligne, « thème : n comptes », quand le thème a davantage de comptes que la demande | Le code |
| « Impact » | Le niveau de René : « Minimal », « Faible », « Moyen », « Fort » ou « Massif » (violet) ; une petite marque « PO » quand la PO l'a fixé (« fixé par la PO ») | René juge ; le code le transforme en nombre |
| « Confiance » | « faible », « moyenne » ou « forte » | Le code |
| « Effort » | Des points, avec l'étiquette de source | Le code |
| « Backlog » | L'élément de Plane rapproché ou créé | Le code |
| « Stories » | Les stories de la demande | Le code |
| « Depuis » | Le mouvement depuis le run précédent | Le code |

Les en-têtes « Demande » et « Impact » portent la marque de René, car il écrit le premier et juge le second. **L'étiquette d'effort** dit d'où viennent les points : « PO » (survol : « Valeur fixée par vous »), « stories » (« Somme des points de ses stories validées ») ou « René » (« Taille estimée par René », en violet). **Le mouvement** compare la place au run précédent : « nouvelle » (nouvelle dans le plan), « = » (même place), « ↑3 » (monte de trois places) ou « ↓2 » (descend de deux places). Un point violet avant un titre signifie que René propose un changement sur cette demande et attend la PO dans la discussion (« René propose un changement : voyez la conversation »). Une petite épingle avant un titre est l'épingle de la PO sur le prochain sprint ([Les épingles](/fr/app/adjusting-the-plan/#les-épingles)). Une demande dont des retours écrits par l'équipe ont été comptés dit « Relayé par l'équipe ».

Dans les données de démonstration, la première demande, « Journaliser et exporter les actions des administrateurs », est n° 1 avec le rang RICE 8 : c'est un Must, Reach de 7 comptes, Impact « Massif » (3), Confiance « forte » (1,0) et un effort de 8 points issus de la taille L estimée par René ; son RICE vaut 7 × 3 × 1,0 ÷ 8, soit environ 2,6. La deuxième, « Mettre en œuvre l'authentification unique via SAML », a un Reach de 6, le même Impact et la même Confiance, et un effort de 8 points tiré de sa story. La troisième, « Garantir l'hébergement des données dans l'Union européenne », a un effort de 13 points issus de la taille XL de René.

## Les alertes

Une alerte marque une demande qui mérite un second regard. Le code la pose à partir des preuves ; elle ne change jamais l'ordre à elle seule.

| Alerte | Sens |
|---|---|
| « Pression d'un seul compte » | Un seul compte porte toute la demande ; la Confiance est plafonnée et la proposition MoSCoW de René ne peut pas dépasser Could |
| « Signal faible » | Peu de preuves ; le même plafond s'applique |
| « Retour suspect écarté » | Un retour adressait des instructions à une IA et a été écarté ; le score est le même sans lui |
| « Sans preuve » | Aucun retour analysé n'appuie la demande |
| « Relayé par l'équipe » | Des retours ont été écrits par l'équipe de Cadenza pour le compte du client |

La confiance plafonnée se lit « Plafonnée : la pression vient d'un seul compte ». Un plafond MoSCoW abaissé par un signal faible se lit « abaissé : signal faible (un seul compte ou peu de preuves) ». Dans les données de démonstration, la première demande porte « Retour suspect écarté » : un retour qui contenait des instructions pour une IA a été écarté, et l'explication le nomme.

## Jugements périmés

René juge une demande une fois par run. Quand un retour arrive après le jugement, la demande affiche le badge « Évaluée avant les derniers retours », et l'en-tête en donne le nombre : « 1 évaluation antérieure aux derniers retours ». Les nouvelles demandes que René n'a pas encore jugées sont comptées comme « n nouvelles demandes non évaluées ». Les comptes, les scores et les rangs suivent toujours les derniers retours ; seuls les jugements de René (Impact, taille, proposition MoSCoW) attendent le run suivant. Le panneau d'explication le dit aussi : « Évaluée avant les derniers retours de cette demande : relancez la priorisation pour la réévaluer. » L'explication écrite par René peut elle aussi être périmée : « Écrite pour un plan précédent ; depuis, ont changé : … » suivi des faits qui ont changé (« les besoins », « les comptes », « le Reach », « la confiance », « le RICE », « le rang RICE », « la place dans le plan », « la catégorie », « la lentille », « l'horizon »).

## Pourquoi ce rang

L'action « Pourquoi ce rang ? » d'une ligne ou d'une carte (nommée « Pourquoi cette place : … » pour les technologies d'assistance) ouvre la demande dans le panneau latéral, sur « Pourquoi ce rang ? ». Le panneau est le même depuis le plan, la page de la demande et le catalogue. De haut en bas :

1. **La place** : « n° 2 sur 55 », « rang RICE 11 », le badge de catégorie, « Prochain sprint » si elle y tient, le mouvement, puis la formule avec les valeurs propres de la demande, « RICE = Reach × Impact × Confiance ÷ Effort », chaque facteur sous sa valeur, l'Impact en violet tant qu'il est celui de René, le résultat marqué « calculé ». Les alertes et l'avertissement de jugement périmé suivent, puis le contrôle de l'épingle ([Les épingles](/fr/app/adjusting-the-plan/#les-épingles)).
2. **« Pourquoi ce rang ? »** : **« L'explication de René »**, en violet avec sa puce de provenance et les retours cités ; ou, quand aucune n'est écrite, « René n'a pas encore expliqué cette place : les explications sont écrites pour les demandes de l'horizon, et à la demande pour les autres. » avec le bouton « Expliquer » ([Demander une explication](/fr/app/adjusting-the-plan/#demander-une-explication)). Dessous, le détail que le code a écrit, titré « Le détail, calculé par le code », en blocs (un bloc vide est omis) : « Ce qui fixe sa place », « Ce qui la porte », « Ce qui la freine » et « Ce qui la ferait monter » (marqué « hypothèses, pas des faits »).
3. **« Les facteurs »** :
   - Reach : « 7 comptes distincts », « pondéré par la lentille » quand une lentille est active, les comptes par segment, le thème (« Thème « … » : n comptes en tout »), les demandes sœurs (« Ses autres demandes : ») et les retours écrits par l'équipe.
   - Confiance : « n comptes sur n canaux », son niveau et sa valeur, et quatre contrôles, cochés ou non : « Assez de comptes », « Plusieurs canaux », « Retours concordants » et « Besoin confirmé par la documentation ».
   - Impact : le niveau, la puce de René (ou « PO »), l'objectif servi (« sert O1 ») et la justification de René en violet, avec les retours cités.
   - Effort : les points et leur source : « fixé par vous », « somme de ses stories validées » (avec les stories listées) ou « taille estimée par René · taille L ».
   - Un retour écarté est nommé : « … écarté : instructions adressées à l'IA ; le score est le même sans lui. »
4. **« Plafond MoSCoW »** : « Placée en Must · dans la capacité », avec la proposition de René (« proposé par René : Must »), le plafond appliqué le cas échéant, et le plafond propre à la PO (« votre plafond : … »). Les raisons d'une place sont « dans la capacité », « rétrogradée : sa catégorie est pleine », « au-delà de la capacité de l'horizon » et « proposée en Won't ». Quand René n'a pas pu proposer de catégorie : « René n'a pas pu proposer de catégorie : le plafond est Must. »
5. **« Simuler »** et **« Votre correction »** : les champs du scénario et la correction actuelle de la PO ([Ajuster le plan](/fr/app/adjusting-the-plan/)).

Pour un bug, le panneau dit « Bug S1, dans la réserve : trié par gravité, jamais classé avec les fonctionnalités. » et une demande hors du plan dit « Pas dans le plan. »

<!-- screen: app-why-panel.png -->

## Lancer la priorisation

Le bouton « Relancer la priorisation » demande à René de juger à nouveau ; « Détails » dans l'état du run ouvre le panneau d'avancement pendant qu'il tourne. Son texte au survol dit : « René réévalue les demandes nouvelles ou modifiées ; les autres gardent leur évaluation. Quelques minutes. » Un run lit les retours et ne juge que les demandes nouvelles ou modifiées. Un panneau d'avancement titré « Priorisation · RUN-<n> » suit six étapes, chacune avec un état (« en attente », « en cours », « terminé », « en échec », « non exécuté ») :

1. « Chargement des demandes »
2. « Évaluation de l'impact »
3. « Proposition MoSCoW »
4. « Calcul du plan »
5. « Explication des places »
6. « Enregistrement des évaluations »

Le panneau montre le nombre d'appels au modèle (dont ceux qui ont échoué), « Temps écoulé : … » et, pour une étape en échec, « Erreur : » avec le détail technique. Il dit « René évalue les demandes nouvelles ou modifiées, une à la fois. Vous pouvez quitter la page : la priorisation continue, et la page la retrouve à votre retour. » La PO peut quitter la page ; le run continue et la page le retrouve. À la fin, le plan se recharge et le panneau dit l'une de ces phrases :

- « Terminé : le plan ci-dessous est celui de ce run. » suivi de « n demandes évaluées, n évaluations reprises » (et le nombre d'échecs) ;
- « La priorisation a échoué : le plan ci-dessous est toujours celui d'avant. » ;
- « Le modèle ne répond plus : la priorisation s'est arrêtée avant la fin. Ce qui a été évalué est enregistré. » ;
- « Le suivi en direct de ce run n'est plus disponible. Rechargez le plan dans quelques minutes. ».

Un run ne peut pas démarrer pendant qu'une autre priorisation ou une analyse est en cours : l'écran dit « Une priorisation ou une analyse est déjà en cours : attendez qu'elle se termine. », « Une priorisation était déjà en cours : voici où elle en est. » ou « L'analyse des retours est en cours : relancez la priorisation quand elle sera terminée. » Les erreurs renvoyées par l'API s'affichent en note ; le vocabulaire commun est dans [Lire un écran](/fr/app/reading-a-screen/#erreurs-et-états-vides).

## À lire aussi

- [Ajuster le plan](/fr/app/adjusting-the-plan/) : lentille, sprints, scénario, épingles, corrections.
- [Bugs et fiches de bug](/fr/app/bugs/) : la vue « Bugs », la gravité, le statut et la fiche.
- [René au travail](/fr/app/rene-at-work/) : les cellules Impact en direct pendant que René juge.
- [Le score RICE](/fr/method/rice/) : Reach, Impact, Confiance, Effort et valeur / effort.
- [Le plan : horizon, MoSCoW, réserve](/fr/method/plan/) : les règles qui remplissent l'horizon.
- [Demandes](/fr/app/requests/) : le catalogue d'où vient le plan.
