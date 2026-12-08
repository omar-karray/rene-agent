---
banner:
  content: 'Page historique, gardée le temps de reconstruire la documentation en trois sections : <a href="/fr/core/">Core</a>, <a href="/fr/console/">Console</a> et <a href="/fr/app/">René App</a>.'
pagefind: false
title: État de démo
description: Une commande sauvegarde l'état de toute la pile, une commande le restaure en 35 secondes environ.
---

Une démo de René passe par des exécutions qui modifient les données : une analyse crée des thèmes, une
priorisation enregistre des scores, une story validée arrive dans Plane. Après une répétition, plus rien n'est là où le
script l'attend. Deux commandes règlent le problème :

```bash
make demo-bake    # sauvegarder l'état actuel de la pile comme état de démo « de référence »
make demo-reset   # le restaurer, puis afficher la durée et un bilan de santé
```

Le plan fixe la barre : une restauration en **moins de 3 minutes**, parce qu'elle tourne une heure avant la démo, et
le script de démo doit pouvoir s'enchaîner trois fois de suite à partir d'elle sans correction manuelle.

## Ce qui est sauvegardé

| Partie | Comment | Pourquoi ainsi |
|---|---|---|
| La base de René (retours, thèmes, exécutions, scores, stories, journal des appels au modèle, checkpoints de LangGraph) | `pg_dump`, restauré en supprimant puis recréant la base, puis `pg_restore` | Une restauration ne fusionne jamais : une table ou une ligne créée après la sauvegarde ne survit pas |
| La base de Plane (son propre Postgres 15 : projets, éléments de travail, intake, commentaires, la clé d'API et le webhook qu'utilise René) | Idem | Plane joue ses migrations au démarrage ; restaurer la sauvegarde de la même version les garde alignées |
| Les messages de Mailpit | Copie de son volume (un fichier SQLite) | Mailpit n'a pas d'import ; une copie de fichier est exacte et prend 0,2 s |
| Le stockage : le compartiment `po-copilot`, le compartiment `uploads` de Plane, et le dossier du stockage `local` | Copie du volume de silo et du dossier local | Copier le volume de silo sauvegarde les deux compartiments d'un coup : les pièces jointes de Plane correspondent toujours à sa base |
| L'horloge de démo (`DEMO_NOW`) | Enregistrée avec la sauvegarde | Voir plus bas |

Le cache de Plane (valkey) n'est pas sauvegardé : une restauration le vide et redémarre les services qui l'utilisent.
La file de tâches de Plane (rabbitmq) est vidée aussi, pour qu'un webhook mis en file après la sauvegarde ne puisse pas
se déclencher sur l'état restauré.

## Comment se déroule une restauration

1. **Des vérifications, avant de toucher à quoi que ce soit.** Une sauvegarde existe et chaque fichier correspond à
   son empreinte ; les services tournent avec les mêmes images qu'au moment de la sauvegarde (une mise à jour de
   Postgres ou de Plane rendrait les sauvegardes incompatibles) ; `DEMO_NOW` est identique ; aucune exécution de graphe
   n'est en cours. Le moindre échec arrête la restauration avec la correction à appliquer, et rien n'a été arrêté.
2. **Arrêter les services qui écrivent les données** : l'API de René, l'API et les workers de Plane, Mailpit et
   silo. Les deux serveurs Postgres restent en marche.
3. **Remplacer** les deux bases, puis les volumes ; vider le cache et la file de Plane.
4. **Redémarrer** et attendre que chaque service se déclare en bonne santé.
5. **Comparer** les comptages de la sauvegarde avec ceux de la pile (retours, thèmes, demandes de fonctionnalités,
   exécutions, stories, points de reprise de LangGraph avec leurs écritures et leurs blobs, sections de l'index de connaissances, éléments de travail
   Plane, messages, fichiers stockés), appeler l'API, l'application web, Plane et
   Mailpit, et lire Plane et Mailpit par les connecteurs avec la propre clé d'API de René. L'index de
   connaissances est le seul comptage affiché sans être comparé : il suit les fichiers de la documentation, pas
   la démo, et l'API redémarrée le remet en phase avec eux, par une
   [reconstruction](/fr/legacy/product/knowledge/) qui reste hors du comptage des exécutions.

Une sauvegarde porte un numéro de format, et une restauration refuse une sauvegarde d'un autre format. Le format 2
compte aussi les écritures et les blobs des points de reprise de LangGraph, parce que l'état de référence contient
désormais un graphe en pause (ci-dessous) : une story en attente du PO vit là, et une restauration qui la perdrait
passerait avec les anciens comptages.

Une sauvegarde s'écrit dans un nouveau dossier et ne remplace la précédente qu'une fois complète : une sauvegarde
ratée ne détruit jamais la dernière bonne. La sauvegarde d'avant est conservée aussi. Une sauvegarde refuse de démarrer
pendant une exécution de graphe, et refuse de se terminer si un comptage a bougé pendant qu'elle sauvegardait. Elle
refuse aussi des vecteurs sur lesquels une démo ne pourrait pas compter : des retours lus pendant que le serveur de
modèles était éteint et qui attendent encore leur vecteur, ou des vecteurs produits par deux moteurs différents
([pourquoi](/fr/legacy/foundations/llm/)) ; le message donne la commande qui répare.

## Restauration de démo et « Reset analysis »

Deux remises à zéro, pour deux usages :

| | `make demo-reset` | Reset analysis |
|---|---|---|
| Pour | Remettre la démo là où son script commence | Essayer de nouveau un modèle ou un prompt sur les mêmes retours |
| Restaure ou efface | Tout l'état de référence : les deux bases, Mailpit, le stockage | Seulement ce que René a tiré des retours : thèmes, demandes, preuves, scores, stories, ses propres éléments de travail dans Plane ; les lectures aussi avec la portée `reading` |
| Historique des exécutions | Ramené à celui de la sauvegarde | Gardé, pour comparer les exécutions suivantes aux précédentes |
| Retours et comptes | Remis tels qu'ils ont été sauvegardés | Gardés tels quels |
| Lancée depuis | `make` seulement : elle arrête et redémarre des conteneurs, et l'API ne pilote jamais Docker | La page Runs de la console développeur, ou `make reanalyze` |

Reset analysis ne touche pas à la sauvegarde et ne change rien à son format. Un `make demo-reset` après elle ramène
l'état de référence comme d'habitude. Voir [Repartir de zéro](/fr/legacy/product/pipeline/#repartir-de-zéro) pour ce que
chaque portée efface et garde.

## Une story en attente du PO

L'état de référence contient une story en pause à la relecture du PO (l'`interrupt()` de LangGraph) : « Paramétrer
la récurrence automatique des tâches », 8 points, INVEST passé après une révision. La démo peut l'ouvrir, lire sa
critique et son estimation, et la valider dans Plane sans attendre une minute de rédaction. Pourquoi cette story : la
première essayée, l'hébergement dans l'UE, a été jugée à raison non estimable par le critique (un engagement
contractuel, pas du logiciel) ; elle faisait un mauvais exemple.

La pause est enregistrée dans la base de René : une sauvegarde la garde et une restauration la ramène. Prouvé
sur la pile, le 2026-12-04 : `make demo-bake`, puis `make demo-reset` : la story attend toujours ; validée, elle est
envoyée dans Plane ; un second `make demo-reset` : elle attend de nouveau.

## L'horloge de démo

La logique relative au temps (« les deux dernières semaines », les pics) lit `DEMO_NOW` au lieu de l'horloge réelle.
La sauvegarde enregistre la valeur avec laquelle tournait l'API. Une restauration refuse de restaurer sous une autre
horloge, et donne la ligne à remettre dans la configuration. Sans cela, les données restaurées seraient lues avec un
autre « maintenant », et le pic planté se déplacerait. Si `DEMO_NOW` est vide au moment de la sauvegarde, celle-ci
prévient que les fenêtres de temps glisseront avec l'horloge réelle. C'est l'horloge figée qui garde le pic stable :
mesuré sur le jeu de données, l'export PDF du Gantt est le seul [thème en hausse](/fr/legacy/product/understand/#les-thèmes-en-hausse-construit)
pour toute date de démo du 2 au 6 décembre.

Les heures des exécutions elles-mêmes ne sont pas du temps de démo : le début d'une exécution et sa durée sont un
journal de ce qui s'est réellement passé, donc la base les horodate avec l'horloge réelle. La console affiche les
vraies durées, et la page Priorisation indique quand le classement a réellement été calculé. Savoir si une exécution
est encore en cours ne passe pas du tout par ses heures : chaque exécution tient un verrou de la base tant que son
processus vit, donc une restauration n'attend jamais une exécution tuée par un redémarrage, et ne tourne jamais à
côté d'une longue ([ADR-056](/fr/core/decisions/)).

## Mesures

Sur la pile de développement (MacBook Pro M1 Pro, Docker), le 2026-12-04, avec une sauvegarde de 4,7 Mo :

| Étape | Durée |
|---|---|
| `make demo-bake` | 9 s |
| `make demo-reset`, quatre fois (les trois premières à la suite) | 37 s, 31 s, 31 s, 37 s |
| dont : restaurer les deux bases et les volumes | environ 3 s |
| dont : redémarrer l'API de Plane et attendre qu'elle soit en bonne santé | environ 25 s |

Chaque restauration a été précédée de changements visibles (un message dans Mailpit, un commentaire sur un élément de
travail Plane, un fichier dans chaque stockage) et chaque comptage est revenu aux valeurs de la sauvegarde.

## Hors périmètre, et pourquoi

- **Prefect** : pas encore dans la pile. Sa base sera une ligne de plus dans la liste des bases sauvegardées quand il
  arrivera.
- **Le modèle d'embeddings** : il tourne sur le serveur de modèles auto-hébergé, hors de la pile ; les fichiers du repli sont un cache d'environ 1,2 Go, téléchargé une fois. Ni l'un ni l'autre n'est de l'état de démo. Les vecteurs, si : ils sont dans la base.
- **Les réponses de modèle enregistrées** (le fournisseur de secours de la démo) : écrites par les évaluations, jamais
  par la démo. Une restauration ne doit pas effacer des enregistrements faits après une sauvegarde.
- **Les réglages basculés à chaud** (fournisseur de modèle actif, stockage actif) : ils vivent dans la mémoire de
  l'API, donc le redémarrage d'une restauration remet les valeurs de la configuration. C'est le comportement voulu.

Le dossier de sauvegarde n'est jamais versionné : les sauvegardes contiennent des empreintes de mots de passe et la
clé d'API de Plane.
