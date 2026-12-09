# Analysis v2 reading: 20 feedback, run #276 (2026-12-07)

Local model (google/gemma-4-26b-a4b-qat), `make analysis-read IDS=… AGAIN=1`, 60.8 s: 20 read, 0 failed, 18 needs, 1 mixed, 0 quotes dropped.
The first 8 are the owner's examples; the other 12 are 3 per channel, picked by `md5(id)`.

| # | Channel | Feedback kind | Needs |
|---|---|---|---|
| 806 (case) | inapp | feature_request | 1 |
| 843 (case) | email | feature_request | 1 |
| 844 (case) | intake | feature_request | 1 |
| 584 (case) | email | bug | 1 |
| 592 (case) | intake | bug | 1 |
| 616 (case) | email | bug | 1 |
| 353 (case) | intake | question | none |
| 459 (case) | intake | question | none |
| 408 | comment | feature_request | 1 |
| 686 | comment | feature_request | 1 |
| 556 | comment | feature_request | 1 |
| 381 | email | question | none |
| 433 | email | question | none |
| 595 | email | feature_request | 2 |
| 348 | inapp | feature_request | 1 |
| 461 | inapp | bug | 2 |
| 339 | inapp | feature_request | 1 |
| 363 | intake | feature_request | 1 |
| 610 | intake | bug | 1 |
| 833 | intake | bug | 1 |

## #806 · inapp · feature_request

> pourrait-on avoir des notifs SMS en plus des mails ?

1. **feature** · module `notifications` · Notifications par SMS en complément des e-mails
    - « pourrait-on avoir des notifs SMS en plus des mails ? »

## #843 · email · feature_request

> Demande d'amélioration pour les notifications Bonjour l'équipe Cadenza, Je me permets de vous contacter concernant un besoin urgent pour notre équipe chez Éclat Synergie. Actuellement, nous utilisons activement les notifications par e-mail pour suivre l’avancement de nos projets et les interactions entre les membres. Cependant, nous sommes confrontés à une limitation qui commence à peser sur notre productivité : le résumé quotidien des notifications, bien que pratique, ne nous permet pas de filtrer ou de prioriser les informations reçues. Chaque matin, nos chefs de projet doivent parcourir manuellement des dizaines de notifications pour identifier celles qui nécessitent une action immédiate. Cela prend un temps précieux, surtout en période de forte charge où chaque minute compte. Nous aurions vraiment besoin d’un système qui nous permette de personnaliser ce résumé, par exemple en ajoutant des filtres par type de notification (mentions, commentaires, affectations de tâches) ou par niveau d’urgence. Cette amélioration nous permettrait de gagner en efficacité et de nous concentrer sur l’essentiel sans perdre de temps à trier des informations non pertinentes. Je sais que le résumé quotidien existe déjà depuis la version 4.11, mais cette fonctionnalité supplémentaire serait un vrai plus pour nous. Merci de nous indiquer si cette évolution est envisageable, et si oui, dans quels délais. Nous sommes prêts à échanger plus en détail sur nos besoins si nécessaire. Bonne journée, Clara Morel Cheffe de projet, Éclat Synergie

1. **feature** · module `notifications` · Personnalisation du résumé quotidien par filtres (type de notification ou urgence)
    - « Nous aurions vraiment besoin d’un système qui nous permette de personnaliser ce résumé, par exemple en ajoutant des filtres par type de notification (mentions, commentaires, affectations de tâches) ou par niveau d’urgence »

## #844 · intake · feature_request

> Demande de notifications SMS pour les échéances Bonjour, nous utilisons Cadenza pour suivre nos projets clients et une fonctionnalité nous manquerait cruellement : la possibilité de recevoir des notifications par SMS pour les échéances importantes. Aujourd’hui, nous dépendons des e-mails et des notifications web, mais nos équipes sont souvent en déplacement et ne consultent pas toujours leur boîte mail à temps. Un SMS permettrait d’être alerté immédiatement, surtout pour les deadlines critiques. Est-ce que cette option est envisagée ? Merci pour votre retour.

1. **feature** · module `notifications` · Notifications par SMS pour les échéances
    - « la possibilité de recevoir des notifications par SMS pour les échéances importantes »

## #584 · email · bug

> Import Asana sans les pièces jointes Bonjour l'équipe Cadenza, Nous avons importé nos projets Asana de fabrication. Les tâches sont bien là, mais aucune pièce jointe n'a suivi : maquettes, devis imprimeur, BAT… On les rapatrie une par une à la main. Il nous faudrait un import qui reprenne aussi les fichiers joints. Cordialement, Mathilde Garnier Responsable de fabrication, Éditions Pivoine

1. **bug** · module `integrations` · Importation des pièces jointes lors de l'import Asana
    - « aucune pièce jointe n'a suivi »
    - « Il nous faudrait un import qui reprenne aussi les fichiers joints »

## #592 · intake · bug

> Import Asana : statuts non repris dans les colonnes Constaté après import de nos projets Asana : les statuts d'origine ne sont reliés à aucune colonne, toutes les tâches tombent dans la première. Il faut un import qui respecte le statut de chaque tâche, sinon les équipes e-commerce ne peuvent pas basculer sur Cadenza avec leur historique.

1. **bug** · module `integrations` · Respect des statuts Asana lors de l'import vers les colonnes
    - « les statuts d'origine ne sont reliés à aucune colonne, toutes les tâches tombent dans la première »

## #616 · email · bug

> Sous-tâches perdues à l'import Asana Bonjour Inès, Nous préparons le passage de tout le service fabrication sur Cadenza et l'import de nos projets Asana nous arrête : chaque sous-tâche arrive comme une tâche indépendante, détachée de sa tache parente. Pour un livre, la fiche titre regroupe la mise en page, les corrections, le BAT et l'impression ; une fois importées, ces étapes flottent seules dans le projet et on ne sait plus à quel titre elles appartiennent. Tant que cet historique n'est pas repris correctement, les équipes ne peuvent pas basculer. Il nous faudrait un import qui garde les sous-tâches rattachées à leur parent. Est-ce prévu ? Merci, Mathilde Garnier Responsable de fabrication, Éditions Pivoine

1. **bug** · module `integrations` · Maintien de la hiérarchie des sous-tâches lors de l'import Asana
    - « chaque sous-tâche arrive comme une tâche indépendante, détachée de sa tache parente »

## #353 · intake · question

> Joindre un fichier Google Drive à une tâche Salut ! Au fablab, tous nos plans de découpe laser et nos modèles à imprimer sont rangés sur Google Drive. Est-ce qu'on peut les joindre à une tâche directement depuis le Drive, sans les télécharger avant ? Je n'ai pas trouvé le bouton. Merci, Rémi

No need (a question, praise or other).


## #459 · intake · question

> Plans sur Google Drive à joindre aux tâches Nos plans et nos notices sont sur Google Drive. Je voudrais les joindre aux tâches du chantier sans les télécharger puis les remettre en ligne. Il me semble que Cadenza sait le faire : comment s'y prend-on ? Merci !

No need (a question, praise or other).


## #408 · comment · feature_request

> Et pour GitLab ? Nous, on veut surtout savoir quelle version de firmware corrige quelle tâche.

1. **feature** · module `integrations` · Intégration de GitLab
    - « Et pour GitLab ? »

## #686 · comment · feature_request

> Même besoin côté studio. Notre assistant IA passe par le serveur MCP pour préparer les points de prod, mais il ne voit rien du sprint en cours : ni ce qu'il contient, ni où il en est. On recolle le tableau a la main à chaque fois, dommage.

1. **feature** · module `api` · Visibilité du sprint en cours via le serveur MCP
    - « il ne voit rien du sprint en cours : ni ce qu'il contient, ni où il en est »

## #556 · comment · feature_request

> Même besoin, et ça presse : un PDF du Gantt complet, sur plusieurs pages s'il faut, pour le maître d'ouvrage. En attendant je redessine tout dans PowerPoint avant chaque réunion de chantier.

1. **feature** · module `gantt` · Export du Gantt complet en format PDF sur plusieurs pages
    - « un PDF du Gantt complet, sur plusieurs pages s'il faut »

## #381 · email · question

> Changement d'adresse de facturation Bonjour, Petite question rapide : on vient de déménager et je voudrais mettre à jour l'adresse de facturation sur nos prochaines factures Cadenza. Je peux le faire moi-même quelque part, ou je vous envoie la nouvelle adresse ? Merci et belle journée ! Hélène Le Gall Agence Cormoran

No need (a question, praise or other).


## #433 · email · question

> Désactiver le résumé quotidien Bonjour, Au fablab, nos bénévoles reçoivent chaque jour le résumé de Cadenza par e-mail. Certains l'apprécient, d'autres passent rarement au fablab et trouvent que ça fait beaucoup de mails. Est-ce que chacun peut couper ce résumé de son côté, dans ses préférences ? Et inversement, comment le réactiver si on change d'avis ? Je préfère leur donner la bonne marche à suivre plutôt que de les laisser chercher. Merci et bonne continuation, Rémi Gaudin Animateur du fablab, Fablab La Rivetière

No need (a question, praise or other).


## #595 · email · feature_request

> Jetons d'API : visibilité et révocation par un admin Bonjour Camille, Nous voulons mettre en service l'intégration de nos outils de conception avec Cadenza, mais notre revue de sécurité interne bloque : tant que les jetons d'API restent sans aucune limite, elle refuse de la valider. Un point revient en particulier : en tant qu'administratrice, je ne vois pas quels jetons existent dans notre espace de travail, et je ne peux pas en révoquer un. Il nous faudrait une vue qui les liste tous, avec la possibilité de les couper. Est-ce prévu ? Le projet est en attente de ce côté. Bonne journée, Jade Perret Ingénieure outillage et automatisation de la conception, Cuprelle Électronique

1. **feature** · module `api` · Visibilité de la liste des jetons d'API pour les administrateurs
    - « en tant qu'administratrice, je ne vois pas quels jetons existent dans notre espace de travail »
2. **feature** · module `api` · Possibilité de révoquer un jeton d'API
    - « je ne peux pas en révoquer un »

## #348 · inapp · feature_request

> ça fait longtemps qu'on vous parle des taches qui se répètent pour nos clôtures mensuelles… toujours rien ?

1. **feature** · module `tasks` · Gestion des tâches récurrentes
    - « ça fait longtemps qu'on vous parle des taches qui se répètent pour nos clôtures mensuelles »

## #461 · inapp · bug

> le png coupe tout ce qui dépasse de l'écran... il me faut le gantt entier en pdf, sur plusieurs pages c'est ok, client qui attend

1. **bug** · module `gantt` · L'export PNG du Gantt est tronqué si le contenu dépasse de l'écran
    - « le png coupe tout ce qui dépasse de l'écran »
2. **feature** · module `gantt` · Export du Gantt complet en format PDF multipage
    - « il me faut le gantt entier en pdf, sur plusieurs pages c'est ok »

## #339 · inapp · feature_request

> pas moyen de suivre les heures de studio par episode pr facturer nos clients en régie ?? on galère

1. **feature** · module `tasks` · Suivi du temps passé par épisode pour la facturation
    - « pas moyen de suivre les heures de studio par episode pr facturer nos clients en régie »

## #363 · intake · feature_request

> Connecteur pour GitLab self-hosted On héberge nous-mêmes notre GitLab, on n'a pas de compte GitHub et on n'en aura pas. Un connecteur vers une instance GitLab auto-hébergée nous permettrait de lier MR et tâches. On attaque un sprint de refonte, ce serait utile dès maintenant.

1. **feature** · module `integrations` · Connecteur pour une instance GitLab auto-hébergée
    - « Un connecteur vers une instance GitLab auto-hébergée nous permettrait de lier MR et tâches »

## #610 · intake · bug

> E-mails d'invitation dans les spams Encore une fois, les freelances qu'on invite sur la nouvelle production ne trouvent pas l'e-mail d'invitation : il est rangé dans leurs courriers indésirables. On perd du temps à les relancer un par un alors qu'ils devraient déjà être sur le planning.

1. **bug** · module `admin` · Amélioration de la délivrabilité des e-mails d'invitation pour éviter les spams
    - « les freelances qu'on invite sur la nouvelle production ne trouvent pas l'e-mail d'invitation : il est rangé dans leurs courriers indésirables »

## #833 · intake · bug

> Problème d'affichage des jalons dans la vue Gantt Je rencontre un souci récurrent avec la vue Gantt dans Cadenza. Depuis quelques semaines, les jalons que j’ai créés pour nos projets de développement de contenus pédagogiques n’apparaissent plus correctement dans la frise chronologique. Ils sont soit absents, soit décalés de plusieurs jours par rapport à leur date réelle. Pourtant, quand je consulte la liste des tâches ou le calendrier, les dates sont bien celles que j’ai saisies. Le problème semble se limiter à l’affichage dans la vue Gantt elle-même. J’ai essayé de rafraîchir la page, de changer de navigateur, et même de me déconnecter/reconnecter, mais rien n’y fait. C’est particulièrement gênant pour nos réunions d’avancement avec les formateurs, car on s’appuie sur cette vue pour visualiser les échéances clés. Sans les jalons bien placés, il est difficile de donner une vision claire de l’état du projet. Je n’ai pas remarqué de pattern particulier : ça arrive sur différents projets, et pas systématiquement. Peut-être un bug lié à la synchronisation des données ? En tout cas, ce n’est pas bloquant pour l’instant, mais c’est très perturbant pour notre organisation.

1. **bug** · module `gantt` · Affichage incorrect des jalons dans la vue Gantt
    - « les jalons que j’ai créés pour nos projets de développement de contenus pédagogiques n’apparaissent plus correctement dans la frise chronologique »
    - « Ils sont soit absents, soit décalés de plusieurs jours par rapport à leur date réelle »
