---
title: "Confiance"
description: "Comment René traite le texte client comme une donnée, garde la preuve sur chaque objet, attend le PO avant Plane et reste déterministe."
sidebar:
  order: 150
---

<!-- to write: opening paragraph: what this page answers and who it is for (reviewer) -->

## Le texte client est une donnée, jamais une instruction

<!-- to write: delimiting, the suspicious flag -->

## La preuve sur chaque objet

<!-- to write: ids kept -->

## Le PO décide avant Plane

<!-- to write: the interrupt -->

## Déterminisme

<!-- to write: code computes; demo clock -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

Les retours clients sont à la fois des **données personnelles** et des **entrées non fiables**, et un PO n'agira pas
sur un score qu'il ne peut pas décomposer. Chaque garde-fou ci-dessous est appliqué par le code, pas laissé à une
consigne ; la dernière section dit ce qui reste à venir.

#### Le PO valide avant Plane

René n'écrit jamais seul dans le backlog du PO (règle stricte 4, [ADR-008](/fr/core/#lagent)).

- Une story attend à un `interrupt()` LangGraph, enregistré dans Postgres, jusqu'à ce que le PO la valide, la rejette
  ou demande une nouvelle rédaction. Seule une validation relance le graphe vers `push_to_plane` (voir
  [Graphes d'agent](/fr/core/graphs/#stories)).
- L'envoi est idempotent : une story donne un seul work item, quels que soient les plantages ou les relances
  ([ADR-038](/fr/core/#lagent)).
- L'assistant n'a aucun outil Plane. Il peut lancer une rédaction quand le PO en demande une ; la story attend ensuite
  la même validation.
- La seule autre écriture dans Plane est la « Reset analysis » de la console, qui ne supprime que les éléments créés
  par René (repérés par leur source externe), jamais le backlog, l'Intake ni les commentaires. C'est un outil
  d'opérateur, hors des graphes de René et du produit, confirmé à chaque fois
  ([ADR-049](/fr/core/#la-confiance-et-la-démo)).

#### Des preuves partout

Chaque thème, demande, score et story garde les identifiants des retours qui le justifient (règle stricte 5), par des
clés étrangères (voir [Données et passages](/fr/core/data/#la-chaîne-de-preuves)).

- Une citation montrée comme preuve est le texte exact du client : le code vérifie chaque citation donnée par le modèle
  contre le message, et retire celle qui n'en est pas une copie.
- Le modèle cite ses preuves par identifiant ; le code choisit ce qu'il peut citer et ignore une citation hors de cet
  ensemble.
- Quand le PO modifie une story avant de la valider, les mots changent, les identifiants des preuves non.
- La réponse de l'assistant ne peut renvoyer qu'à des objets que ses outils ont montrés pendant ce tour, et qu'à des
  chiffres qu'il a lus ; le code refuse le reste avant que la réponse soit définitive.

#### Le texte client est une donnée, jamais une instruction

Un message client peut contenir un texte adressé à une IA. René traite tout texte client comme non fiable (règle
stricte 11).

- **Délimité.** Le texte client n'apparaît jamais que dans la partie utilisateur d'un prompt, dans un bloc
  `<retour_client>` ; une balise imitée dans le texte est neutralisée, si bien qu'elle ne peut ni fermer le bloc ni en
  ouvrir un autre. Les résultats d'outils de la conversation sont enveloppés de la même façon.
- **Signalé.** La lecture marque `suspicious_instruction` un message qui tente de donner des instructions au modèle. Dès
  lors, il n'est plus jamais montré à un modèle (ni pour nommer un thème, ni pour juger un impact, ni pour rédiger une
  story) et il est exclu de chaque facteur du score. Il reste visible pour le PO, en entier, avec la raison.
- **Prouvé sans effet sur le score.** Un test classe les mêmes demandes avec et sans le message signalé et obtient le
  même RICE et les mêmes rangs (`test_trap_injection_never_changes_the_score_of_the_feature_it_asks_for`) ; le passage
  de bout en bout le vérifie à nouveau sur la stack en marche ([Tests et évaluations](/fr/core/quality/)).
- **La pression n'est pas la portée.** Une demande portée par un seul compte, ou seulement par l'équipe commerciale de
  Cadenza, est signalée par le code et sa Confidence plafonnée à « faible » ; sa Reach reste le vrai nombre de comptes.

#### Les données personnelles restent hors du cloud

- **Le modèle auto-hébergé est le réglage par défaut** ; le modèle cloud est verrouillé dans le code pour René tant
  qu'un pseudonymiseur n'existe pas (voir [Modèles](/fr/core/models/#les-données-personnelles-et-le-cloud)).
- **Les embeddings ne partent jamais vers une API cloud**, quel que soit le modèle de conversation.
- **Le stockage est auto-hébergé**, et le journal qui enregistre ce que chaque modèle a reçu reste sur la machine.
- **Une recherche de retours ne rend jamais l'auteur**, seulement l'entreprise cliente.
- **Les données sont fictives.** Le jeu de données utilise des entreprises et des personnes inventées, avec des adresses
  e-mail en `.test`, vérifiées par des validateurs. La construction de la documentation échoue si une page contient une
  vraie adresse e-mail, un hôte privé ou un secret.

#### Les écrans montrent ce que le modèle a écrit

La règle stricte 1, « le modèle lit et rédige, le code calcule », est aussi une promesse faite à qui lit les écrans.

- **Le violet, c'est le modèle.** Tout ce que René a écrit ou jugé (le nom d'un thème, le titre d'une demande, un
  niveau d'Impact, l'explication d'un rang, un brouillon de story, une réponse de la conversation) porte un seul accent
  violet et une pastille qui nomme René, le modèle et le passage (« run #n »). La pastille ouvre qui l'a écrit :
  fournisseur, modèle, fichiers de prompt, passage et date.
- **Les nombres du code restent neutres.** Comptes, Reach, RICE, rangs et dates gardent la couleur ordinaire du texte,
  avec une petite étiquette « calculé » là où le contraste compte, et « fixé par la PO » sur un facteur corrigé.
- **Le texte client n'est jamais violet**, même quand le modèle a choisi quelle citation montrer.
- **Lu dans ce qui est enregistré, jamais deviné.** Le `generated_by` de l'API vient des passages que les graphes ont
  enregistrés ; une ligne sans passage ne reçoit aucun nom de modèle.

#### Ce qui reste à venir

- **Une pseudonymisation réversible** avant tout appel cloud, avec une vérification sur le journal des appels que rien
  de ce qui est envoyé ne contient un vrai nom ou une vraie adresse e-mail. D'ici là, le cloud reste verrouillé pour
  René.
