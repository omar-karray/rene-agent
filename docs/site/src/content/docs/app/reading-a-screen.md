---
title: "Reading a screen"
description: "The conventions shared by every screen: violet for AI-written content, provenance chips, neutral numbers, evidence ids, badges and keyboard shortcuts."
sidebar:
  order: 20
---

Every screen of René App mixes three authors: René (a language model), the code, and the PO. This page explains how the screens mark each author in the same way everywhere, so that a PO who is asked « where does this number come from? » can answer from the screen alone. It also lists the controls every screen shares: the two-pane workspaces, hover cards, error and empty states, and the keyboard shortcuts of the whole app. The screens are French by default; labels are quoted as they appear, with an English gloss the first time.

## AI-written content is violet

Whatever the model judged or wrote is set in one violet accent: the reading of a feedback item, a theme's name and summary, a request's title and description, an Impact level and its justification, the explanation of a rank, a story's text, an answer in the chat. A long block gets a thin violet rule on its left; a short text inline gets René's mark before it, a small mark of the product.

## Two colours, two writers

The PO's own words have their own colour: a pale yellow-green, with a small person mark and the chip « Vous » (You). A title René wrote carries René's mark in violet; when the PO renames a theme or a request, the title takes the PO's colour and mark, and its tooltip says « Renommé par vous » (Renamed by you). Other tooltips are « Modifié par vous » (Changed by you) and « Reformulé par vous » (Reworded by you).

The mark goes to whoever wrote the final words, and the change history decides: a René proposal the PO applied as written stays René's; a text the PO then reworded is the PO's. A new analysis never replaces a title the PO chose. Next to an Impact level the PO set, the mark « fixé par la PO » (set by the PO) says the same.

When the PO edits a text René wrote, the PO's words sit on their colour inside René's text, so a reader sees which words are whose. [Your edits and René's](/app/your-edits/) describes this marked edit and where each edit happens. While René is working, rows, cards and the navigation show it live: [René at work](/app/rene-at-work/).

A draft story waiting for review says « Brouillon écrit par le modèle : relisez-le et corrigez-le avant de valider. » (Draft written by the model: read it and correct it before approving.)

Customer text is never violet, even when René chose which sentence to quote. It is shown as plain text, the customer's own words, and it is never treated as an instruction. See [The side panel](/app/side-panel/) for how a feedback item shows both its words and René's reading.

## Provenance chips

Next to AI-written content, a small violet chip names who wrote it: « René · medium » or « René · gemma-4 », and on the screens that show the run, « · RUN-&lt;n&gt; ». The word after « René » is the short name of the model family. When the API cannot tell which model wrote an item, the chip says « René » alone and never guesses a model.

A click on the chip opens « Écrit par le modèle » (Written by the model), a small card with:

| Row | Content |
|---|---|
| « Fournisseur » (Provider) | « Serveur auto-hébergé » (self-hosted server) for the local model, or « Mistral (cloud) ». When the self-hosted server has a display name in the configuration, the chip shows that name instead. |
| « Modèle » (Model) | The full model id. |
| « Prompts » | The prompts behind the text. |
| « Exécution » (Run) | The run, as a key `RUN-<n>`. |
| « Date » | When it was written. |

When the model is known but the run is not, the card says « Exécution exacte non identifiable : l'horloge de démo est figée. » (The exact run cannot be identified: the demo clock is frozen.) When the model itself is not recorded, it says « Le modèle qui l'a écrit n'est pas enregistré pour cet élément. » (The model that wrote it is not recorded for this item.)

Every card ends on the rule the whole product follows: « Le modèle lit et rédige. Les nombres, les rangs, les scores et les dates sont calculés par le code. » (The model reads and writes. Numbers, ranks, scores and dates are computed by code.)

In the chat, a similar violet chip names the model that answers (« medium · Mistral » or « gemma-4 · Local »). Its menu is described on [The chat window](/assistant/window/).

## Numbers computed by code are neutral

Counts, accounts, Reach, Confidence, RICE, ranks, severities, points of capacity and dates are set in plain ink, in a monospaced figure style, never in violet. Code computes the same input the same way every time.

Where the contrast teaches something, a small dashed « calculé » (computed) mark sits beside a value. It appears, for instance, next to a RICE score, whose Impact factor is violet because the model judged it. Its tooltip says « Calculé par le code à partir des données, sans modèle. » (Computed by the code from the data, without a model.)

When the PO overrides a judgment (an Impact level, an Effort, a MoSCoW ceiling), the value leaves the violet and takes a small « fixé par la PO » mark. A bug's severity works the same way: the badge keeps the severity computed by code and shows the PO's beside it, « Gravité du code : S2 · La vôtre : S1 » for instance, with the person mark on the PO's value; « Celle du calcul » in the severity dialog removes the PO's. See [Bugs and bug sheets](/app/bugs/). The model's value is never lost: the PO can go back to it. See [Adjusting the plan](/app/adjusting-the-plan/).

## Evidence ids

Every theme, score and story keeps the feedback that justifies it. Each feedback item has an id of the form `FB-<n>`, shown as a small monospaced chip; requests, themes and stories have their own (`REQ-<n>`, `TH-<n>`, `US-<n>`). Work items in Plane keep their Plane reference. The prefix tells what the id names; the number alone means nothing.

Clicking an id, a title or a row opens the object in [the side panel](/app/side-panel/), without leaving the page. The panel closes only on the PO's own click outside it, on its ✕ or on <kbd>Esc</kbd>. A feedback id names a message; the panel then shows the customer's words, René's reading of them, and where they led.

## Status badges

Colour is a signal and always comes with text. The label carries the meaning; the colour only repeats it.

| Colour | Meaning | Examples |
|---|---|---|
| Amber | Attention | « En hausse » (Rising), « Signalé » / « Retour signalé » (Flagged), a story waiting for review |
| Red | Bugs | « Bug · S1 » tinted with a solid mark, « Bug · S2 » outlined with a hollow mark, « Bug · S3 » neutral |
| Blue | What the last run just made | « Nouveau » (New) on a bug first reported since the last visit |
| Green | Fine or approved | « Opérationnel » (Operational), « Livré » (Delivered), an approved or pushed story |
| Neutral | Everything else | a feature's kind, a plain status |

A bug's badge reads « Bug · S1 », « Bug · S2 » or « Bug · S3 »; its tooltip gives the level: « Bloquant et large » (Blocking and wide), « Bloquant ou large » (Blocking or wide), « Ni bloquant ni large » (Neither blocking nor wide). [Bug triage](/method/bug-triage/) explains the rule.

The chat's model chip and the model choice in « Réglages » use status words for the model providers: the provider names « Local » and « Mistral », and the problems « injoignable » (unreachable), « mal configuré » (misconfigured) and « modèle absent » (model missing). [System status and settings](/app/settings/) lists the health words.

## Two-pane workspaces

« Flux » shows two panes side by side (the feed and the backlog) around a divider.

- **Drag the divider** to set the width of the panes; the layout is stored per browser. « Largeur des colonnes » (Width of the columns) is its name for screen readers, and its tooltip says « Glisser pour régler la largeur, double-clic pour revenir à la répartition par défaut (flèches au clavier). » (Drag to set the width, double-click to return to the default split, arrow keys on the keyboard.)
- **Double-click the divider**, or press <kbd>Enter</kbd> on it, to return to the default split.
- **With the keyboard**, focus the divider and use the arrow keys (<kbd>←</kbd> <kbd>→</kbd> on a vertical divider, <kbd>↑</kbd> <kbd>↓</kbd> on a horizontal one); <kbd>Shift</kbd> makes the steps bigger; <kbd>Home</kbd> and <kbd>End</kbd> go to the limits.
- **The width and the fold.** In « Flux » the width of the panes is kept in the browser from one visit to the next; a fold lasts only for the visit.
- **Fold a pane** with the button in its header: « Replier « Retours » » (Fold "Retours"). A folded pane becomes a slim rail; « Déplier « Retours » » (Unfold) brings it back. Only one pane is folded at a time. <kbd>[</kbd> folds the first pane and <kbd>]</kbd> the second, when the window is at least 1100 px wide and the focus is not in a text field.
- **Below 1100 px** the two panes become two tabs, one visible at a time.

« Stories » is a two-pane workspace too: the list and the reading of the selected story or bug sheet. Under 1100 px its panes become the tabs « Stories » and « Lecture » (Reading).

## Hover cards

Pausing the pointer on an object chip (or focusing it with the keyboard) opens a small card, after a short delay, with what the PO needs to decide whether to open it:

- a request: its full title, its kind, where it stands in the backlog, its evidence;
- a theme: its full name and its size;
- a story: its title and its status;
- a work item: its Plane reference and title;
- a title the PO changed shows the chip « Vous »;
- a feedback item: its channel, date and account (a company, never a person), and the first words of its text. A flagged feedback item says so and shows no extract.

The key inside the card opens the object in the side panel too. No card appears for the object the panel already shows.

## Errors and empty states

A list with nothing to show says why, in a calm one-line note, never a blank area: for example « Aucun retour ne correspond à ces filtres. » or « Aucune modification pour l'instant. ». Each screen's page names its own empty states.

When the API cannot be reached or refuses a request, a red note gives a plain-words message, then the technical detail from the server in English, after « Détail technique : » (Technical detail:). The messages by cause:

| Cause | Message |
|---|---|
| No answer from the API | « L'API de René ne répond pas. Vérifiez l'état du système, puis réessayez. » |
| Not found (404) | « Élément introuvable. » |
| Conflict (409) | « Action impossible pour l'instant : une autre action est en cours ou déjà faite. » |
| Invalid value (422) | « La demande a été refusée : une valeur n'est pas valide. » |
| The model answered badly (502, 503) | « Le modèle n'a pas répondu correctement. Réessayez dans un instant, ou changez de modèle dans les réglages. » |
| Any other status | « Erreur inattendue de l'API (HTTP &lt;status&gt;). » |

An amber note (instead of red) marks an expected refusal, such as a run already going. « Réessayer » (Retry) appears where trying again makes sense. While data loads, grey placeholders of the same size as the real rows hold the place, and « Chargement… » is the loading label.

## Keyboard shortcuts

| Keys | Where | What it does |
|---|---|---|
| <kbd>⌘</kbd> <kbd>K</kbd> (<kbd>Ctrl</kbd> <kbd>K</kbd> on Windows and Linux) | Everywhere | Opens René's chat window, or reduces it when it is open: « Ouvrir ou réduire » |
| <kbd>Enter</kbd> | Chat message box | Sends the message |
| <kbd>Shift</kbd> <kbd>Enter</kbd> | Chat message box | New line |
| <kbd>Esc</kbd> | Side panel | Closes the panel and gives the focus back to what opened it |
| <kbd>Esc</kbd> | « Flux » | Closes the panel first; then clears the checked rows, then the chosen feedback, then the backlog filter |
| <kbd>Esc</kbd> | A field being edited in the panel | Leaves the field; the panel stays open |
| <kbd>j</kbd> / <kbd>k</kbd> | « Flux » | Next / previous feedback; with <kbd>Shift</kbd>, extends the selection |
| <kbd>o</kbd> or <kbd>Enter</kbd> | « Flux » | Opens the feedback in the panel |
| <kbd>u</kbd> / <kbd>U</kbd> | « Flux » | Marks the feedback read or unread / marks the whole view read |
| <kbd>x</kbd> | « Flux » | Checks the feedback |
| <kbd>a</kbd> | « Flux » | Sends the checked feedback to René's analysis |
| <kbd>/</kbd> | « Flux » and « Stories » | Goes to the search field |
| <kbd>?</kbd> | « Flux » | Opens the sheet « Raccourcis clavier » (Keyboard shortcuts) |
| <kbd>J</kbd> / <kbd>K</kbd> | « Stories » (list layout) | Next / previous story or bug sheet |
| <kbd>Tab</kbd> / <kbd>Shift</kbd> <kbd>Tab</kbd> | Side panel | Loops inside the panel |
| <kbd>[</kbd> / <kbd>]</kbd> | Two-pane workspaces (1100 px and wider) | Folds or unfolds the first / the second pane |
| <kbd>←</kbd> <kbd>→</kbd> <kbd>↑</kbd> <kbd>↓</kbd>, <kbd>Shift</kbd>, <kbd>Home</kbd>, <kbd>End</kbd>, <kbd>Enter</kbd> | Focused divider | Moves, moves further, goes to a limit, resets the split |
| <kbd>↑</kbd> <kbd>↓</kbd>, <kbd>Enter</kbd> or <kbd>Tab</kbd>, <kbd>Esc</kbd> | `@` picker and `/` menu in the chat | Moves, picks, closes |

The feed keys never act while the PO is typing in a field, with a modifier other than <kbd>Shift</kbd>, or under a dialog or a menu. The chat's other keys (window sizes, history, threads) are on [The chat window](/assistant/window/).

## Related

- [The side panel](/app/side-panel/): the one panel that opens every object of the chain.
- [Your edits and René's](/app/your-edits/): the PO's colour, the marked edit, undo.
- [René at work](/app/rene-at-work/): what the screens show while René works.
- [René's method](/method/): who judges, who computes, and why the colours mean what they mean.
- [The chat window](/assistant/window/): the keys and sizes of René's window.
- [Adjusting the plan](/app/adjusting-the-plan/): how a PO's value replaces a model's.
