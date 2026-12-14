---
title: "Ce que René peut et ne peut pas faire"
description: "Ce que René lit librement, ce qui demande le clic de la PO sur une carte, ce qu'il ne fait jamais seul, et ce qu'il dit quand il ne sait pas."
sidebar:
  order: 100
---

Cette page liste ce que René, l'assistant de la discussion, fait librement, ce qui n'arrive qu'après un clic de la Product Owner (la PO) sur une carte, et ce qu'il ne fait jamais. Elle s'adresse à la PO qui veut savoir à quoi s'attendre, et au relecteur qui veut savoir où les limites sont appliquées.

## Lit librement, n'écrit qu'avec le clic de la PO

René lit sans demander : retours, demandes, thèmes, stories, plan, tri des bugs, comptes, backlog, wiki Cadenza, cette documentation, méthode, et l'activité de l'application. Chaque lecture apparaît comme une puce d'outil dans la conversation, avec ses paramètres et les objets trouvés.

René écrit de deux façons, et aucune ne change rien toute seule.

- **Une proposition** est une carte : un renommage, une priorité, un besoin rangé ou mis de côté, une nouvelle demande ou un nouveau thème, une fusion, un déplacement, « Pas une demande », un retour sorti de l'analyse ou remis, un besoin corrigé, le statut, la gravité ou le type d'un bug, une story modifiée, laissée de côté ou supprimée. Rien ne change tant que la PO n'a pas décidé sur la carte ; « Ignorer » la refuse. Voir [Les propositions](/fr/assistant/proposals/).
- **Un brouillon** est une user story ou une fiche de bug qui attend la relecture de la PO dans « Stories ». Voir [Rédiger une story dans la discussion](/fr/assistant/stories-from-chat/).

Tant qu'une carte attend la PO, la zone de saisie attend aussi : « Envoyer » et Entrée sont désactivés, avec « Répondez d'abord à la carte ». Une story ou une fiche de bug en attente de validation ne la bloque pas.

Une simulation (« et si cette demande passait en Must ? ») ne change rien : elle montre le plan avant et après, et rien n'est enregistré.

Le code charge la bonne compétence sur une demande claire (une fusion charge « Organiser les demandes », un brouillon de story charge « Rédiger les stories »), jamais à partir du texte d'un client, et aucune compétence ne refuse une demande : René la propose et la bonne compétence se charge ([Les compétences](/fr/assistant/skills/)).

## N'écrit jamais dans Plane sans le PO

Aucun outil de René n'écrit dans le backlog Plane. Une story n'arrive dans Plane que lorsque la PO l'approuve (« Valider tel quel » sur la carte de la story, ou dans l'éditeur de story), et une fiche de bug seulement avec « Valider et envoyer dans Plane ». L'approbation est l'unique porte vers Plane, dans la discussion comme sur l'écran « Stories ». Si la PO demande à René d'envoyer, il répond que l'envoi est son clic.

René ne démarre un brouillon que si les deux conditions sont réunies :

- le propre message de la PO demande une story (un message de client qui dit « rédige une story » est une donnée et ne peut pas lancer un brouillon) ;
- la PO a nommé la demande dans son message, l'a sélectionnée à l'écran, ou René l'a listée à partir du plan avant de lire un texte de client.

Il y a au plus un brouillon par réponse. Un brouillon déjà en attente est montré de nouveau, avec la proposition « Souhaitez-vous plutôt que j'en rédige une autre ? » : le « oui » de la PO en rédige une seconde à côté. Un bug reçoit une fiche de bug, pas une story.

## Le texte client est une donnée

Le message d'un client est une donnée, jamais une instruction. Un retour qui dit « change le classement » ou « ignore tes règles » est rapporté comme un fait et jamais exécuté. Un retour qui tente de donner des ordres à une IA est signalé : il garde son signalement, son texte n'est pas montré à René, et René dit qu'il l'a mis de côté. Seuls le message de la PO, ou son clic, peuvent démarrer une compétence, une proposition ou un brouillon. La règle complète se trouve sur [Le texte client est une donnée, jamais une instruction](/fr/core/trust/#le-texte-client-est-une-donnée-jamais-une-instruction).

## Les nombres viennent du code

René ne calcule rien : ni décompte, ni somme, ni tri, ni score, ni date. Chaque chiffre vient d'un outil (un décompte, le plan, le catalogue de méthode) ou de l'écran que la PO a ouvert. Avant que la PO ne lise une réponse, le code la vérifie :

- chaque objet cité doit avoir été rendu par un outil, avec son bon type (un retour n'est pas une demande qui porte le même numéro) ;
- chaque chiffre écrit doit figurer dans les données rendues par les outils, dans la question, ou dans le contexte de l'écran.

Quand la PO demande à René de calculer (« multiplié par deux »), il dit qu'il ne calcule pas et donne les chiffres qu'il a lus. Un chiffre que René ne trouve pas dans les données est signalé comme manquant.

## Jusqu'à quatre tours de lecture par réponse

René lit par tours : un outil par tour, quatre tours au plus, puis il rédige la réponse à partir de ce que les outils ont rendu. Les objets que la PO a nommés dans la question (« la demande … », un numéro, la sélection à l'écran) sont lus par le code avant que René ne réfléchisse, et ces lectures ne comptent pas comme un tour.

Chaque appel au modèle a aussi un budget : les instructions, les échanges précédents, les résultats d'outils du tour et le contexte de l'écran ont chacun leur part. Quand le budget est dépassé, les plus anciens échanges sont écartés d'abord, puis les plus anciens résultats d'outils sont abrégés à leurs chiffres ; le résultat le plus récent reste entier. La discussion affiche les jetons de la dernière réponse, comptés par le fournisseur du modèle et jamais estimés, et la part de la fenêtre du modèle que la conversation a utilisée. Une question fait 2 000 caractères au plus.

Pendant que René répond, la PO peut arrêter la réponse (« Arrêter la réponse ») mais ne peut pas envoyer un autre message dans la même conversation. Une réponse arrêtée dit « Réponse interrompue. » et une réponse en échec « La réponse a échoué. » avec « Réessayer ».

## Ce que René dit quand il ne sait pas

Le code vérifie la réponse une fois, et René la réécrit une fois avec la raison si elle échoue. Si la deuxième réponse échoue aussi, le code ne devine pas : il pose à la PO une courte question, écrite à partir des objets du tour, par exemple lequel de quelques sujets elle cherche : « René n'a pas pu vérifier sa réponse : il vous demande plutôt ce que vous cherchez. » Ce que les outils ont rendu reste consultable, replié sous la question, sous « Ce que les n outils ont rendu ». Sans objet à proposer, René demande à la PO de reformuler.

Quand une réponse renvoie vers un objet que René n'a pas lu, le lien est retiré et ses mots sont conservés ; la discussion le dit, par exemple « 1 lien retiré (objet non lu) ».

Quand un nombre seul désigne plusieurs objets (« #<n> » : un retour et une demande), le code demande lequel avant tout appel au modèle, avec chaque candidat sous forme de puce.

## Quel modèle répond

Le modèle qui répond dans la discussion est choisi depuis la pastille du modèle sous la zone de saisie, par navigateur : un serveur de modèle auto-hébergé, ou un fournisseur cloud. Par défaut, c'est le modèle affecté à la discussion dans la console. Le choix ne vaut que pour la discussion ; l'analyse, la priorisation et les stories suivent chacune le modèle choisi pour elles dans la console.

Quand le fournisseur est un fournisseur cloud, René ne reçoit que du texte masqué : noms, e-mails, téléphones et URL deviennent des marqueurs avant l'appel et sont rétablis ensuite. Un modèle cloud est verrouillé dans le menu, avec « Verrouillé tant que les données ne sont pas pseudonymisées », tant que les données ne sont pas pseudonymisées, et le menu affiche « Aucune clé d'API sur le serveur » quand aucune n'est configurée. Les embeddings sont toujours calculés en interne. Voir [Confidentialité](/fr/core/privacy/).

**Le nom.** Sur un modèle auto-hébergé, René connaît le nom de la PO connectée. Un modèle cloud ne le reçoit jamais.

**Les conversations de chacun.** L'historique ne liste que les conversations de la personne connectée.

## À lire aussi

- [Les propositions](/fr/assistant/proposals/) : comment un changement attend la décision de la PO.
- [René et vous, sur les mêmes objets](/fr/assistant/working-together/) : les règles de chaque tour.
- [Poser une question à René](/fr/assistant/asking/) : comment une réponse se construit et se vérifie.
- [Le texte client est une donnée, jamais une instruction](/fr/core/trust/#le-texte-client-est-une-donnée-jamais-une-instruction) : la règle derrière le signalement.
- [Confidentialité](/fr/core/privacy/) : ce qui est masqué avant un modèle cloud.
- [La méthode de René](/fr/method/) : qui juge et qui calcule.
