---
title: Notes de version 4.13
book: Notes de version
slug: notes-de-version-4-13
tags: [notes de version, 4.13, automatisations, portail client, clients, offres]
sources: [release 4.13, BL-28, BL-29, product.automations, product.client_portal, product.reporting, company.plans]
days_ago: 14
---

# Notes de version 4.13

## Version 4.13 : nouveautés principales

La version 4.13 rend disponibles pour tous les espaces de travail concernés les deux fonctions ouvertes en bêta avec
la version 4.12 : les **automatisations** et le **portail client**. Elle leur ajoute l'historique des exécutions des
automatisations et la date d'expiration des liens du portail.

## Version 4.13 : automatisations

Une automatisation est une règle « quand… si… alors… » attachée à un projet : quand une tâche est créée, change de
statut, change de responsable, reçoit une étiquette ou un commentaire, et si elle remplit les conditions choisies,
alors Cadenza exécute les actions prévues.

- Actions possibles : déplacer la tâche dans une colonne, assigner un membre, ajouter ou retirer une étiquette,
  publier un commentaire, envoyer un e-mail à un membre ou à une adresse externe, par exemple celle du client.
- Une automatisation s'exécute une seule fois par événement, et une action faite par une automatisation ne déclenche
  pas d'autre automatisation.
- Nouveau en 4.13 : l'historique des exécutions des 30 derniers jours, pour chaque automatisation.
- Offres : Business (jusqu'à 20 automatisations actives par espace de travail) et Enterprise (sans limite).

## Version 4.13 : portail client

Le portail client montre à un client externe, par un lien et sans compte Cadenza, l'avancement de son projet en
lecture seule : la part des tâches terminées, la liste des jalons avec leur état, et les tâches que l'équipe a cochées
« Visible dans le portail ». Les commentaires, les pièces jointes, les responsables et les tâches non cochées n'y
apparaissent jamais.

- Le lien est révocable à tout moment.
- Nouveau en 4.13 : une date d'expiration facultative pour le lien.
- Offres : Team, Business et Enterprise.

## Version 4.13 : ce qui n'est pas inclus

- Automatisations : pas de déclencheur lié aux échéances, pas de règle commune à plusieurs projets, pas de règle
  planifiée.
- Portail client : le client ne peut ni commenter ni valider ; le portail n'affiche pas de vue Gantt et ne s'exporte
  pas.

## Version 4.13 : pour qui

Les automatisations s'adressent aux équipes qui répètent les mêmes gestes à chaque étape d'une tâche, et à celles qui
doivent prévenir un client quand un livrable est prêt. Le portail client s'adresse aux agences, studios, cabinets et
opérateurs qui rendent compte régulièrement à un client ou à des élus.

## Version 4.13 : références internes

- Automatisations : élément de backlog BL-28 (13 points), module Automatisations.
- Portail client : élément de backlog BL-29 (8 points), module Portail client, PRD « PRD : Portail client » ; la
  suite est suivie dans BL-30.
- Le portail client contribue au résultat clé KR2.2 (faire passer le NPS des agences de 31 à 40).
