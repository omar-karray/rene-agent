---
title: "Signing in"
description: "René's sign-in page, its messages, how long a session lasts, signing out, the two roles, and how several people work in René at the same time."
sidebar:
  order: 135
---

On a deployment that has the sign-in, every address of René opens on a sign-in page first. This page describes that page, what its messages mean, how long a session lasts, the roles, and what changes when several people use René together. A machine without the sign-in, such as a developer's own stack, has no such page and runs a local session ([Settings and system status](/app/settings/)). Labels are French, as in the product; each is glossed once in English.

## The sign-in page

The page is at `/connexion`. It is dark, like René. It shows René's mark, the name « René » with its line, « le copilote des Product Owners de Cadenza », and at the foot the notice « Cadenza est un éditeur SaaS fictif. » (Cadenza is a fictional SaaS publisher.) A FR / EN switch sits beside the form: the page speaks French by default and English on request.

The form has two fields and a button:

- « Identifiant ou e-mail » (User name or e-mail);
- « Mot de passe » (Password), with a control to show or hide it (« Afficher le mot de passe », « Masquer le mot de passe »);
- « Se connecter » (Sign in), which reads « Connexion… » while the sign-in is checked.

The user name and password are handed out by the person who runs the deployment. There is no sign-up on the page. Once signed in, you land where you were going, or on the home screen.

## What the messages mean

| Message | When |
|---|---|
| « Identifiant ou mot de passe incorrect. » | The name or the password is wrong. The page does not say which. |
| « Trop de tentatives. Réessayez dans quelques minutes. » | Too many failed tries: the account, or the network address, is locked for a short while. |
| « Votre session a expiré. » | The session ended. The page adds « Reconnectez-vous pour reprendre où vous en étiez. » or, when it knows the page you wanted, that signing in brings you back to it. |
| « Vous êtes déconnecté. » | You signed out. « Reconnectez-vous quand vous voulez. » |
| « Accès refusé » | You are signed in, but your account does not have access to the page you asked for. The page names the account and says « Demandez l'accès à un administrateur. » It also offers « Se déconnecter ». |

## How long a session lasts

A session lasts at most **12 hours** and ends after **2 hours without activity**. When it ends, the next click takes you to the sign-in page with « Votre session a expiré. » Five wrong passwords on one account within ten minutes lock that account for fifteen minutes. Twenty failed tries from one network address in ten minutes also lock that address for a while.

## Signing out

The account menu, the avatar at the right of the header, has « Se déconnecter » (Sign out). It ends the session for René, Plane and the mailbox at once: one sign-in covers the three. It brings you to the sign-in page with « Vous êtes déconnecté. »

## The roles

An account has one of two roles. The account menu shows the role.

| Role | Can do |
|---|---|
| « Administrateur » (Administrator) | Everything: use René App, run and change things from the developer console, and open Plane and the mailbox. |
| « Relecteur » (Reviewer) | Use René App, open Plane and the mailbox, and **read** the developer console without changing anything. A control that would change something in the console is disabled, with the note « Admins only: this account is read-only ». |

## Several people at once

Each person has their own conversations with René: another person's threads are not shown to you. Each person also has their own guided analysis session. When one person is analysing a feedback, « Flux » shows it as « En cours d'analyse par » followed by their name, and other people's analyses skip it, so two people never decide the same feedback. A claim frees itself after **30 minutes** without a decision, and when its owner stops the session, so a closed tab never blocks anyone. See [Guided analysis](/app/guided-analysis/).

## Under the hood

The gate that stands in front of every address is described on [Sign-in and access](/core/sign-in/).
