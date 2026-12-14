---
title: "Confidentialité"
description: "Comment les données personnelles sont masquées avant que quoi que ce soit n'atteigne le modèle cloud, et comment cela est vérifié."
sidebar:
  order: 140
---

Cette page décrit comment René tient les données personnelles à l'écart du modèle cloud : ce qui est masqué, les marqueurs de remplacement, l'endroit où le masquage s'applique et comment il est démontré. Elle s'adresse aux relecteurs techniques et aux développeurs. La règle est appliquée dans le code : aucune donnée personnelle brute ne part vers un fournisseur tiers, et les embeddings ne vont jamais vers une API cloud. Un fournisseur est masqué selon sa **classe de confidentialité**, jamais selon son nom : Mistral, et tout fournisseur qu'un administrateur ajoute dans la console sans confirmer qu'il est auto-hébergé, sont tiers ; le serveur de modèles auto-hébergé ne l'est pas, et le texte envoyé là reste sur la machine.

## Ce qui est masqué

Le masquage est une pseudonymisation : une valeur personnelle devient un marqueur stable à l'aller, et le marqueur est restauré au retour. Le code de `api/app/core/redaction.py` détecte deux types de valeur :

- **Des motifs** : adresses e-mail, numéros de téléphone (formes françaises et internationales) et URL.
- **Des noms issus des données propres de René, jamais devinés** : les personnes (auteurs de retours, contacts des comptes, équipe de Cadenza) et les organisations clientes (noms de comptes, mots distinctifs de ces noms, leurs domaines). Un nom est reconnu sans tenir compte de la casse ni des accents, sur des frontières de mot, le plus long d'abord (un nom complet avant un prénom). Un mot isolé d'un nom n'est reconnu que s'il est écrit avec une majuscule, et les mots courants, les particules et les noms de famille qui sont des mots de tous les jours ne sont jamais reconnus seuls.

Ce qui n'est pas masqué : le nom de Cadenza lui-même, ses produits et ses modules, les identifiants et les clés (la preuve de René s'appuie dessus, et un identifiant ne désigne personne en dehors de la base de René), les dates, les montants et les chiffres. Une personne ou une société citée dans un texte mais absente des données de René n'est pas détectée : il n'y a pas de devinette.

Le lexique est lu à chaque appel cloud dans la base de données (les comptes et chaque auteur de retour) et dans des fichiers (le fichier CRM, l'équipe de l'entreprise, les auteurs du jeu de données et les lots du générateur). Un auteur de retour ingéré à l'instant est donc connu. Une source illisible fait échouer l'appel avant tout envoi.

## Marqueurs de remplacement

| Marqueur | Remplace |
|---|---|
| `[PERSONNE_<n>]` | Le nom d'une personne |
| `[ORGANISATION_<n>]` | Une organisation cliente |
| `[EMAIL_<n>]` | Une adresse e-mail |
| `[TELEPHONE_<n>]` | Un numéro de téléphone |
| `[URL_<n>]` | Une URL |

Les marqueurs sont en français, comme les prompts qui les entourent, si bien que le modèle lit « [PERSONNE_2] signale… » comme une phrase. Ils utilisent des crochets, qu'aucun délimiteur de René n'emploie. Ils sont numérotés par type, selon la première apparition dans une même charge utile, de sorte qu'une conversation qui grandit et qui est renvoyée en entier garde ses numéros. Une valeur écrite d'une façon reçoit un marqueur : « Hexalis » et « Groupe Hexalis » sont deux valeurs, chacune restaurée avec ses propres mots exacts, ce qui garantit qu'une citation restaurée reste une copie mot pour mot du texte du client.

## Où le masquage s'applique

Le masquage vit dans `LLMClient`, dans `api/app/core/llm/client.py`, dans le paquet qui parle aux modèles de discussion : aucun graphe ne connaît les marqueurs. Un client construit pour un fournisseur tiers détient un masqueur ; chaque appel, nouvel essai compris, reçoit un seul masquage, pour qu'une valeur garde un seul marqueur sur toute la charge utile.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Le masquage autour d'un appel cloud
  accDescr: Le texte qu'un graphe veut envoyer, avec noms, e-mails, numéros de téléphone et URL, est masqué en marqueurs. Le texte masqué part vers le fournisseur cloud. La réponse, avec ses marqueurs, est restaurée en valeurs réelles avant que du code ne la lise. Le registre des appels garde le texte masqué.
  text[Texte d'un graphe<br/>mots du client, noms]
  mask[Masquer<br/>marqueurs]
  cloud[Fournisseur cloud<br/>Mistral ou tout fournisseur tiers]
  unmask[Restaurer<br/>valeurs réelles]
  graph[Code du graphe<br/>lit la réponse]
  log[Registre des appels<br/>texte masqué seulement]
  text --> mask --> cloud --> unmask --> graph
  mask --> log
  class text,graph,log src
  class mask,unmask step
  class cloud ext
```

<figcaption>Masquage à l'aller, restauration au retour, dans la couche fournisseur ; le registre montre ce qui a quitté la machine.</figcaption>
</figure>

- **À l'aller :** le texte de chaque message, les résultats d'outils, les arguments des appels d'outils et le texte d'erreur du nouvel essai.
- **Au retour, avant que du code ne les lise :** une réponse structurée (avant la vérification de l'appelant, de sorte qu'une citation restaurée soit comparée aux mots propres du client), les appels d'outils d'un tour d'outil (avant l'exécution de l'outil), chaque instantané diffusé (un marqueur coupé en son milieu est retenu) et le texte libre du bac à sable.
- **Le registre des appels** enregistre ce que le modèle de discussion a reçu et répondu, c'est-à-dire le texte masqué, et jamais la table de correspondance.

Les appels à un fournisseur auto-hébergé ne sont pas masqués : le texte ne quitte jamais la machine. **Le nom de la PO** suit la même règle : les prompts de l'assistant ne le disent qu'à un fournisseur auto-hébergé, et aucun fournisseur cloud ne le reçoit jamais.

Le générateur de retours, un outil de développement qui écrit aussi le retour client de test de Flux, peut tourner sur un modèle cloud. Il utilise une autre garde : une porte à sens unique qui refuse tout texte non construit à partir du canon de l'entreprise fictive ou des réponses propres à l'exécution, puis nettoie encore les adresses e-mail et les numéros de téléphone. Cette garde ne débloque que le client du générateur ; le routeur de René exige toujours le masqueur.

## Comment c'est vérifié

- **`make pii-check`** et la vérification « Confidentialité » de la console parcourent les appels du registre des appels passés sur le fournisseur Mistral : instructions, messages, résultats d'outils et réponse du modèle. Elles utilisent les détecteurs du masquage lui-même sur le lexique du jour. La vérification passe avec 0 constat ; chaque constat est rapporté avec son exécution, son appel et son étape, de sorte qu'une fuite remonte jusqu'à son prompt. Elle est en lecture seule : une requête, rien d'écrit, rien d'envoyé.
- **Les tests** démontrent qu'un client cloud ne peut pas exister sans masqueur, qu'il n'envoie que du texte masqué pour chaque forme d'appel (structuré, tour d'outil, flux), et que le routeur de René refuse la garde du générateur comme substitut.
- **La limite, dite clairement :** la vérification ne lit que les appels consignés sur Mistral, pas ceux d'un autre fournisseur tiers ajouté dans la console, que le masquage couvre mais que la vérification ne parcourt pas. Elle ne voit pas un nom absent des données de René, puisque ce nom n'est pas dans le lexique. Elle couvre les appels que les graphes consignent ; le rédacteur des jeux de questions ne consigne aucun appel, et son masquage est démontré par les tests hors ligne.

## À lire aussi

- [Modèles et fournisseurs](/fr/core/models/) : les fournisseurs, leur classe de confidentialité et l'endroit où tournent les embeddings.
- [Confiance](/fr/core/trust/) : le texte client comme donnée, et les autres garde-fous.
- [Commandes](/fr/core/commands/) : `pii-check` et les autres vérifications.
