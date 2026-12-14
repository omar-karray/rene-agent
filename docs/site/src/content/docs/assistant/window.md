---
title: "The chat window"
description: "How to open, size, move and search the chat window, and its keyboard shortcuts."
sidebar:
  order: 20
---

René's chat is one window that follows the PO across every screen of the app. This page covers the window itself: how it opens, its four sizes, how it is moved, the buttons of its header, the threads and the history, the notices of finished runs, the composer, the model and skill chips and every keyboard shortcut. How to ask a question is on [Asking René](/assistant/asking/). A **thread** is one conversation with René, kept with its messages; the window shows one thread at a time.

<img src="/screens/en/light/chat-window.png" alt="René's chat window with an answer that cites feedback ids and a theme." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/en/dark/chat-window.png" alt="René's chat window with an answer that cites feedback ids and a theme." class="light:sl-hidden" loading="lazy" />

## Opening René

On a first visit, René opens docked on the left, beside the page (see « Docked » below). Reduced, the chat is a pill at the bottom left of the screen. At rest it reads « Demander à René » (Ask René) with its shortcut, « ⌘K » on a Mac and « Ctrl K » elsewhere; the tooltip says « Ouvrir ou réduire : ⌘K » (Open or reduce). Once a conversation is going, the pill reads « René · » followed by the thread's title (cut to the pill's width; the whole title shows on hover), so the PO sees which thread it reopens.

The pill has two other states: « Réponse en cours… » with a pulsing violet dot while René writes, and « Nouvelle réponse » with a dot when an answer arrived while the window was reduced.

- Click the pill to open the window, or press <kbd>⌘</kbd> <kbd>K</kbd> (<kbd>Ctrl</kbd> <kbd>K</kbd> on Windows and Linux) anywhere in the app. The shortcut replaces the browser's own and puts the cursor in the composer.
- With the window open and the cursor inside it, the same shortcut reduces it to the pill. With the window open and the cursor elsewhere, it moves the cursor into the composer.
- The pill can be dragged anywhere on screen: press on it and move more than a few pixels (a shorter move is a click that opens the window), or focus it and use the arrow keys (« Flèches du clavier pour déplacer la pastille »). It stays inside the screen and, while the side panel is open, to the left of it.

The window's state (open or reduced, floating or docked, size, position, pill position) is remembered per browser: after the first visit, René opens the way the PO left him. The open thread is remembered too: a reload brings the same conversation back, and a reply that is still being written keeps writing while the PO moves between screens.

## Window sizes

The window has four sizes.

| Size | What it is |
|---|---|
| Pill (strip) | The reduced state: one pill, bottom left until the PO moves it. |
| Open, floating | A window of 420 × 620 pixels by default, bottom left, that can be moved and resized. |
| Large | « Agrandir » (Enlarge): 720 pixels wide and 85 % of the screen's height, with its own position. « Taille normale » (Normal size) returns to the floating size and place. |
| Docked | « Ancrer à gauche » (Dock on the left): a full-height panel on the left, below the top bar, that pushes the page to the right so nothing is covered. « Fenêtre flottante » (Floating window) undocks it. |

Below 640 pixels of width the open window is a full-width bottom sheet; it is never docked there, and it closes when the PO opens something in the page.

To change the size, drag the edges of the floating window (the cursor shows the direction), or focus the handle « Redimensionner la fenêtre (flèches du clavier) » (Resize the window, arrow keys) and press the arrow keys: 24 pixels a step, four times that with <kbd>Shift</kbd>. Resizing a large window turns it into a normal one at the new size. A floating window is at least 360 × 420 pixels and always stays inside the screen. The docked panel is at least 360 pixels wide and at most 45 % of the screen; drag its right edge or focus « Largeur du panneau (flèches du clavier) » (Panel width) and use <kbd>←</kbd> <kbd>→</kbd>, <kbd>Home</kbd> for the narrowest and <kbd>End</kbd> for the widest.

To move a floating window, drag its header (anywhere but on a button), drag the grip on its left, or focus the grip, « Déplacer la fenêtre (flèches du clavier) » (Move the window, arrow keys), and use the arrow keys.

The side panel opens at the right edge and neither moves, shrinks nor hides the window: the window stays above it where the PO put it, its default place at the bottom left stays clear of it, and the pill keeps to the left of the panel while it is open. The window stays open and keeps its thread when the PO changes screen. A reduced window grows from the pill and shrinks back into it.

The header holds, from left to right, the grip (floating only), the title « René » (followed by the thread's title once there is one; the whole title is in its tooltip) and these buttons:

| Button | What it does |
|---|---|
| « Conversations précédentes » | Opens the history (next section). |
| « Nouvelle conversation » | Starts an empty thread. Disabled while a reply is being written: « Arrêtez la réponse en cours avant d'ouvrir une nouvelle conversation. » |
| « Ancrer à gauche » / « Fenêtre flottante » | Docks or undocks the window. |
| « Agrandir » / « Taille normale » | Large size and back (floating only). |
| « Réduire » | Reduces the window to the pill. |

A small button next to the title, « Copier l'identifiant de la conversation » (confirmed by « Identifiant copié »), copies the thread's identifier, which the developer console uses to find the same thread.

## Threads and history

« Conversations précédentes » opens the list « Conversations », which replaces the thread view until it is closed (« Fermer les conversations »).

- The list is grouped by « Aujourd'hui » (Today), « Hier » (Yesterday), « Cette semaine » (This week) and « Plus ancien » (Older). Each row shows the title, the number of exchanges (« 3 échanges ») and, for the open thread, the mark « Conversation ouverte ». A thread started in the developer console carries the tag « console » (« Commencée dans la console de développement »).
- « Rechercher une conversation » filters the list as you type (case and accents do not matter); with no match it says « Aucune conversation ne contient « … ». » An empty history says « Aucune conversation pour l'instant. » While loading: « Chargement des conversations… »; on failure: « Les conversations ne peuvent pas être chargées. »
- A click, or <kbd>Enter</kbd>, opens a thread with its messages and the cards it contained.
- The list shows only the signed-in person's own conversations: another person's threads are never listed or opened.
- « Renommer » changes the title: type the new title (« Titre de la conversation ») and press <kbd>Enter</kbd> to save or <kbd>Esc</kbd> to cancel (« Entrée pour enregistrer, Échap pour annuler »). A thread's title is its first question, shortened, until the PO renames it.
- « Supprimer » asks for confirmation: « Supprimer cette conversation ? Son texte est effacé partout. » (Delete this conversation? Its text is erased everywhere.) The answer is « Supprimer » or « Annuler ». Deleting erases the thread for real; it cannot be undone. While René is writing a reply the deletion is refused: « Arrêtez la réponse en cours avant de supprimer cette conversation. »
- When an action fails the list says « L'action a échoué : » with the reason.

## Run notices

When a run of the pipeline ends while a conversation is open, the window shows a small chip written by code, never by René: a **run notice**. At most three are kept, newest last, in a region named « Traitements terminés ». The chips read:

| Run | Finished | Failed | Interrupted |
|---|---|---|---|
| Ingestion | « Retours ingérés » | « Ingestion en échec » | « Ingestion interrompue » |
| Analysis | « Analyse terminée » | « Analyse en échec » | « Analyse interrompue » |
| Prioritization | « Classement mis à jour » | « Priorisation en échec » | « Priorisation interrompue » |

A chip is followed by « voir » (see). Clicking it sends a ready-made question to René, for example « L'analyse RUN-<n> est terminée : quoi de neuf ? »; its tooltip is « Demander à René : « … » ». René never starts a turn by himself: a notice only waits for that click. A click is refused while a reply is being written (« Attendez la fin de la réponse en cours. »). « Masquer cet avis » (Hide this notice) removes a chip. A new conversation starts with no notice, and notices are not saved in the thread.

## The composer and the line under it

The text field says « Posez une question à René… » (Ask René a question…). A new, empty thread shows the name « René » with the line « le copilote des Product Owners de Cadenza », then « Posez vos questions sur les retours clients, le classement, les bugs ou une story. Chaque chiffre vient des données, chaque source s'ouvre d'un clic. » and up to four starters ([Asking René](/assistant/asking/#starters)), those of the selected object first. A message is at most 2,000 characters.

Above the field, the subject bar shows « Sujet » and « À l'écran » ([René and you, on the same objects](/assistant/working-together/#the-subject-follows-the-screen)). The field and its controls share one frame. Its bottom row holds, from left to right:

- the **model chip** (next section);
- the **skill chip**: « Compétence ▾ » when no skill is active, else the active skill's title. Its menu, « Compétence de René », lists the skills and « Quitter » ([Skills](/assistant/skills/));
- the **tokens** of the last reply (« 1,8 k jetons »), with a ring;
- the **send icon**: « Envoyer »; « Envoi… » shows while it goes. While René writes it becomes « Arrêter la réponse ».

Below the frame, a quiet hint line lists the keys (see « Keyboard »).

- **While a card waits.** When a card of the thread waits for the PO's decision (a proposal, a step card of the guided analysis, a cleanup card), « Envoyer » and Enter are disabled and the words « Répondez d'abord à la carte » show beside the button. The text typed stays in the field. A story or a bug sheet waiting for validation does not block the composer.
- **While René answers**, the window shows the phase: « En attente du modèle : il termine une autre demande… », « Réflexion… », « Consultation des données… », « Rédaction de la réponse… », then « Vérification des chiffres… ». While the model writes, a status line reads « René écrit… » and changes its phrase every few seconds. A story being drafted shows « Rédaction de la story… » with its steps (« lecture de la demande », « premier jet », « relecture INVEST », « correction », « estimation »).
- The text of the answer appears as a draft while code checks it: « Vérification… ». If the first version fails the check, the window says « La première version n'a pas passé la vérification : René la corrige. »
- An interrupted reply says « Réponse interrompue. »; a failed one « La réponse a échoué. » with « Réessayer » and, folded, « Détail technique ».
- « Copier la réponse » copies an answer (« Copié » confirms).
- **« Pendant ce temps ».** At the top of the thread, a block lists what the PO did elsewhere since the last turn (a story sent, a change made on a page, an S1 bug raised by a run), newest first, each line written by code. « Masquer cette ligne » hides a line. A click on a card of the thread is not listed there: René's reaction is a line in the thread at the time of the click.

### The model chip

The model chip shows « Modèle : <name>. Changer de modèle » and opens « Modèle de la conversation ». The entries are grouped « Auto-hébergé » (self-hosted) and « Cloud ». The default entry reads « Par défaut » with « Choisi dans la console : <label> », the model assigned to the chat in the console. The choice applies only to the PO's conversations with René, in this browser; analysis, prioritization and stories each follow the model chosen for them in the console. A cloud entry can be locked: « Verrouillé tant que les données ne sont pas pseudonymisées », or « Aucune clé d'API sur le serveur ». The menu may also say « Chargement des modèles… », « La liste des modèles ne répond pas pour l'instant. » or, while a reply is under way, « Une réponse est en cours : vous changerez de modèle une fois qu'elle sera finie. » If the chosen model is not offered any more, René answers with the default and says so: « Votre modèle n'est plus proposé : René répond avec <label>. »

### The tokens

« 1,8 k jetons » (tokens) with a ring that fills as the model's context window fills. The tooltip gives the last reply (« Dernière réponse »: tokens in and out, number of model calls, the window used out of its size with a percentage) and the whole conversation (« Conversation »: total tokens over the number of replies), and says « Comptés par le fournisseur du modèle, jamais estimés. » (Counted by the model's provider, never estimated.) The meter appears once the first reply has finished.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: The four states of the chat window
  accDescr: The chat is a pill, opened with a click or the shortcut. Open, it is a floating window, which can be enlarged to a large window or docked on the left as a panel. The reduce button returns every open state to the pill.
  pill[Pill]
  floating[Floating window<br/>420 by 620]
  large[Large window<br/>720 wide]
  docked[Docked panel<br/>on the left]
  pill -- click or shortcut --> floating
  floating -- Agrandir --> large
  large -- Taille normale --> floating
  floating -- Ancrer à gauche --> docked
  docked -- Fenêtre flottante --> floating
  floating -- Réduire --> pill
  large -- Réduire --> pill
  docked -- Réduire --> pill
  class pill,floating,large,docked step
```

<figcaption>The PO chooses the state; the window keeps it across pages and reloads.</figcaption>
</figure>

## Keyboard

The shortcuts of the whole app are listed on [Reading a screen](/app/reading-a-screen/#keyboard-shortcuts). Those of the chat:

| Keys | Where | What they do |
|---|---|---|
| <kbd>⌘</kbd> <kbd>K</kbd> / <kbd>Ctrl</kbd> <kbd>K</kbd> | Anywhere | Open the window and focus the composer; from inside the open window, reduce it. |
| <kbd>Enter</kbd> | Composer | Send the message (disabled while a card waits). |
| <kbd>Shift</kbd> <kbd>Enter</kbd> | Composer | New line. |
| <kbd>Esc</kbd> | In the window | Stop the reply being written; with no reply under way, reduce the window to the pill. |
| <kbd>↑</kbd> <kbd>↓</kbd> <kbd>Enter</kbd> <kbd>Tab</kbd> <kbd>Esc</kbd> | `@` picker, `/` menu | Choose, insert, close ([Asking René](/assistant/asking/#mentioning-an-object), [Skills](/assistant/skills/)). |
| Arrow keys | Focused grip, resize handle or pill | Move the window or the pill, or resize the window, 24 pixels a step, four times with <kbd>Shift</kbd>. |
| <kbd>←</kbd> <kbd>→</kbd> <kbd>Home</kbd> <kbd>End</kbd> | Focused edge of the docked panel | Change its width; narrowest and widest. |
| <kbd>↑</kbd> <kbd>↓</kbd> <kbd>Enter</kbd> <kbd>Esc</kbd> | History | Walk the rows (« Flèches pour parcourir, Entrée pour ouvrir, Échap pour fermer »), open a thread, close the history. |
| <kbd>Enter</kbd> <kbd>Esc</kbd> | Renaming a thread | Save, cancel. |

The hint under the composer says the same in French, after the two shortcuts: « @ un objet · / une compétence · Entrée pour envoyer · Maj+Entrée pour aller à la ligne · Échap pour arrêter ou réduire ». In a narrow window it is cut at the end; the whole line shows on hover.

## Related

- [Asking René](/assistant/asking/): the subject bar, the `@` picker, what René reads and how an answer is checked.
- [Proposals](/assistant/proposals/): the cards that appear in the thread.
- [Skills](/assistant/skills/): the `/` menu and the skill chip.
- [René and you, on the same objects](/assistant/working-together/): the subject, the cards and « Pendant ce temps ».
- [Reading a screen](/app/reading-a-screen/): the shortcuts of the whole app.
