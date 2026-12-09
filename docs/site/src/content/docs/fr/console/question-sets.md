---
title: "Jeux de questions"
description: "Ce qu'est un jeu de questions, comment fonctionnent ses poignées et la raison de chaque question, et quels jeux sont en lecture seule."
sidebar:
  order: 150
---

<!-- to write: opening paragraph: what this page answers and who it is for (console user, developer) -->

## Ce qu'est un jeu de questions

<!-- to write: definition -->

## Les poignées

<!-- to write: how questions point at data -->

## Le pourquoi de chaque question

<!-- to write: rationale -->

## Jeux en lecture seule

<!-- to write: which -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

L'écran « Question sets » (`/console/questions`) écrit des jeux de questions à poser à René dans le chat, sur les
objets que contiennent les données en ce moment, chacune avec ce qu'une bonne réponse doit appeler, affirmer et citer.
Le même jeu peut se poser à la main dans le chat et passer dans l'évaluation de l'assistant. C'est un outil de la
console, pas un graphe de René : il lit l'état de René sans le changer et n'écrit rien d'autre que ses propres
fichiers.

#### Qui fait quoi

La règle de tout le projet s'applique : le modèle lit et écrit, le code calcule.

- **Le code choisit les sujets.** Pour chaque question, le code choisit une couche de l'évaluation, un angle (ce
  qu'un PO veut savoir sur un type d'objet : le rang d'une demande, la tendance d'un thème, un compte, une section du
  wiki) et l'objet, désigné par une poignée comme « la demande au rang 2 » ou « le plus gros thème ». Avec une
  graine : mêmes données, mêmes réglages et même graine donnent les mêmes sujets.
- **Le code calcule la réponse attendue** : la poignée résolue sur les données lues (les chiffres et les objets à
  citer), et les outils qu'une bonne réponse appelle d'abord. Le modèle ne voit, n'écrit ni ne devine jamais un fait
  attendu.
- **Le modèle formule la question**, en français, comme un PO la taperait, un appel structuré par question, vérifié
  par le code avec une relance ; une question refusée deux fois est écartée et le jeu dit pourquoi.

Le graphe est `questiongen` : `read_state` → `pick_subjects` → `write_questions` → `save_set` (voir
[Graphes](/fr/console/runs/)). Il écrit avec le **modèle actif**, comme le chat ; avec Replay actif (des réponses
enregistrées seulement), il ne peut pas démarrer.

#### Le formulaire

« New set » demande :

- « Questions » : de 1 à 40.
- « Layers » : des poids sur les sept couches de l'évaluation (Objects ; Backlog ; Figures ; Wiki ; Docs and method ;
  News, work, customers ; Safety), ou le mélange de l'évaluation elle-même.
- « Seed » : mêmes données et même graine, mêmes objets ; ou un tirage au hasard.
- « Instruction » (facultative, 500 caractères au plus) : oriente la formulation en français (ton, situation,
  vocabulaire). Elle ne change jamais les objets, les couches ni les faits attendus, et elle est refusée si elle
  contient une adresse e-mail, un lien ou un numéro de téléphone.

« Write N questions » lance le jeu en arrière-plan ; ses étapes se suivent en direct. Un jeu est refusé pendant
qu'un autre s'écrit, ou pendant qu'une ingestion, une analyse, une priorisation ou un effacement change les données
qu'il lirait.

#### La vue d'un jeu

Un jeu s'ouvre en tableau, une ligne par question :

- « # » : l'identifiant de la question et sa couche.
- « Question » : le texte, prêt à coller dans le chat, avec un bouton de copie ; dessous, l'angle choisi par le code.
- « Expected tool » : les outils qu'une bonne réponse appelle d'abord (les outils pas encore construits sont marqués
  « planned »).
- « Expected facts » : les chiffres et les objets qu'une bonne réponse affirme et cite, calculés par le code.
- « Thread » : un champ pour le fil du chat où la question a été posée. On y colle l'identifiant du fil, copié dans
  l'en-tête du chat (`chat-` suivi de 32 caractères hexadécimaux) ; il est enregistré dans le fichier du jeu à la
  touche Entrée ou quand le champ perd le focus, et refusé si ce n'est pas un identifiant de fil.

Au-dessus du tableau : « Copy all » (toutes les questions, une par ligne), un sélecteur de jeu, et la façon dont le
jeu a été fait : le modèle, les appels, les tokens et le temps, la graine, les passages d'analyse et de priorisation
dont il a lu les données, le nombre de retours et de demandes classées, la version du prompt, la consigne s'il y en a
une, les couches que les données n'ont pas pu remplir, et les questions écartées par les vérifications.

#### Le fichier

Chaque jeu est un fichier YAML, `evals/assistant/sets/<set>.yaml`. Chaque question a les mêmes clés que les questions
de l'évaluation elle-même (`evals/assistant/questions.yaml`) : son identifiant, sa couche, le modèle de question avec
ses marqueurs d'objets, les liaisons, les outils, les outils prévus, les chiffres, les citations et le cas de
sécurité. Le jeu ajoute ce qu'il faut à une personne pour la poser à la main et vérifier la réponse : le texte tel
qu'écrit sur ces données, les faits attendus, les objets concernés, et l'identifiant du fil. Le fichier dit aussi
comment il a été fait. Les écritures sont atomiques.

Le même jeu passe donc dans l'évaluation :

```
make eval-assistant SET=<set>
```

L'évaluation lit le jeu comme son propre fichier et résout de nouveau chaque poignée sur les données où elle tourne :
un jeu reste valable après un changement des données. Code : `api/app/questiongen/`, `web/app/console/questions/`.
