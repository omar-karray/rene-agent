# Beta rev 2 — René's conversation map

Internal (not published, rule 14). The companion of [`BETA_REV2_PLAN.md`](BETA_REV2_PLAN.md). This document
covers:

- every skill, when it loads and unloads by itself;
- what each PO control does;
- every path René can take inside a skill, with the exact words he says.

It gives the owner one place to see the paths of a PO ↔ René conversation, and it gives the builders the
spec: each table row becomes a test.

**How to read it**

- ✅ the line exists today, copied from the code (`api/app/assistant/guided/lines.py`, `web/lib/i18n/fr.ts`,
  `web/app/(produit)/_components/chat/guided-step.tsx`);
- 🆕 a line or path proposed for rev 2;
- 🔧 a line that exists today and changes in rev 2.
- **Who writes it:** **code** = a fixed sentence filled with code's facts (instant, no model call, tested
  line by line); **model** = René's answer, guided by the skill's method and checked by the evals.
- Placeholders: `FB-n` a feedback, `REQ-m` a request, `TH-t` a theme, `US-s` a story, `CAD-c` a Plane item,
  « … » a need's or title's words.

---

## 0. Every message: René's path through the assistant (`app/assistant/graph/`)

Every message the PO sends runs the same LangGraph graph: one turn, checkpointed on the thread. A skill does
not change the graph. It changes two things only: the tools the `agent` node binds, and the method its system
prompt carries. The guided analysis is a branch of this graph that calls no model.

### 0.1 Today (v2.6)

```mermaid
flowchart TD
    M([PO message · or a card button · or a guided button]) --> P[prepare · code]
    P -->|guided step: /analyser, a guided button,<br>in the skill: oui / non / Passer / Arrêter / Reprendre| G[guide · code, no model]
    P -->|bare number naming several objects, or<br>« l'autre » / « celle-ci » naming nothing| C[clarify · code, no model]
    P -->|anything else| RI[read_intent]
    G --> E1([END: step text + card])
    C --> E2([END: « Lequel : REQ-382 ou FB-382 ? »])
    RI -->|inside a skill: skipped, the skill is the intent| AG
    RI -->|what_if, read holds| T1[tools · code's call: simulate_ranking]
    RI -->|docs, read holds| T2[tools · code's call: search scope=docs]
    RI -->|change / question / read does not hold| AG[agent · model + bound tools]
    T1 & T2 -->|ok| AN
    T1 & T2 -->|tool error| AG
    AG -->|one valid tool call| T[tools · runs it]
    T --> AG
    AG -->|invalid call: one retry with the error, in French| AG
    AG -->|no tool call, or 4 rounds reached| AN[answer · structured, checked by code]
    AN -->|check passes| E3([END: answer + chips + cards])
    AN -->|refused: one retry with the reasons| AN
    AN -->|refused twice| FB[fallback · code: a short question, or the figures read]
    FB --> E4([END])
```

**Node by node: what can happen, and what the PO sees**

| Node | Who | Branches and guards | What the PO sees |
|---|---|---|---|
| **prepare** | code | 1. repairs a tool call a crashed turn left open · 2. checks the screen's selection in the database · 3. a bare number (« #382 ») → the one object, or `clarify` · 4. a `/command` → starts that skill · 5. a guided step → `guide` · 6. resolves « ce retour », « celle-ci » (the focus) and **prefetches** the objects named (no model round) · 7. a short « oui » after René offered a story → that story (owner rule C) · 8. a typed « oui » / « non » with exactly one proposal waiting → applies or ignores it through its own graph (code, not the model) · 9. hints: what-if, computation, René's docs · 10. `writable`: what a write may name; `seen`: what the answer may cite · 11. catch-up: what happened since her last message | nothing yet (the status line) |
| **guide** | code | the guided analysis step (§3); no model | the step text + the card |
| **clarify** | code | asks which object, by key | « Lequel : … ? » |
| **read_intent** | code first, else one small structured model call | 4 intents: `what_if` → code runs `simulate_ranking`; `docs` → code runs the docs search; `change` → agent with proposal tools + a note; `question` → agent. **Skipped inside a skill.** Low confidence → agent, with the reason recorded | a chip « auto » when code called the tool |
| **agent** | model | binds the set's tools, or **the skill's only**; a what-if gets `simulate_ranking` alone in round 1; **one call per round, max 4 rounds**; unknown tool or bad arguments → one retry with the error; a text reply without a tool call ends the loop (**its text is never shown**, rule 2) | a chip per tool call |
| **tools** | code | runs the call; result wrapped in `<donnees_outil>` (rule 11); the same read twice → a short note; **the focus moves only on what was chosen before any customer text was read**; **a write may only name what was shown before it**; a `ToolError` becomes the tool's answer | a chip; a **card** for a proposal or a story |
| **answer** | model, structured (`Answer`) | `AnswerCheck` refuses: a citation no tool showed, a key linked to the wrong object, a figure absent from the data, a section named by words that are not its heading, rewriting a story the PO already sees. One retry with the French reasons; links to unread objects are removed (words kept) | the streamed answer |
| **fallback** | code | refused twice → a short question built from the turn's objects (« Je ne suis pas sûr de ce que vous cherchez à propos de … : … ou … ? »); a computation asked → « je ne calcule pas » + the figures read | the question, the tools' lines folded under it |
| **failure** | code | the model server fails: timeout, 5xx, 4xx, or an internal error | one French line + « Réessayer » when it makes sense (« Le modèle n'a pas répondu à temps. », « Mistral ne répond pas pour le moment (erreur 503 de son service). ») |

**A plain question, step by step (today)**

```mermaid
sequenceDiagram
    autonumber
    actor PO
    participant W as Chat (web)
    participant P as prepare (code)
    participant I as read_intent
    participant A as agent (model)
    participant T as tools (code)
    participant R as answer (model + check)
    PO->>W: « pourquoi REQ-272 est 3e ? »
    W->>P: message + page + selection
    P->>P: selection checked, REQ-272 prefetched, catch-up noted
    P->>I: no command, no guided step, nothing to clarify
    I->>I: rules first, else one small call: question
    I->>A: agent loop
    A->>T: get_items(REQ-272) or list_items(sort=rank)
    T-->>A: data in donnees_outil, chip to the PO
    A->>R: no more tool call
    R->>R: AnswerCheck: every figure and key read?
    alt check passes
        R-->>PO: streamed answer + chips
    else refused once
        R->>R: one retry with the French reasons
    else refused twice
        R-->>PO: code's short question (fallback)
    end
```

**A change the PO asks for (today, thread 70a702dd turns 16–17)**

```mermaid
sequenceDiagram
    autonumber
    actor PO
    participant G as graph (prepare to answer)
    participant T as propose_rename (code)
    participant CH as Changes (code)
    PO->>G: « /organiser … renomme REQ-272 en Corriger l'export des tâches »
    G-->>PO: René proposes a title, no card yet
    PO->>G: « ok renomme le stp »
    G->>T: propose_rename(REQ-272, title)
    T->>CH: proposal 33, waiting
    CH-->>PO: card: Appliquer · Modifier · Ignorer
    G-->>PO: « La proposition … est en attente de votre validation sur la carte. »
    PO->>CH: Appliquer
    CH->>CH: rename applied, change log, Annuler possible
    Note over PO,CH: 🆕 rev 2: René answers the click with « C'est fait : REQ-272 s'appelle maintenant « … ». »
```

### 0.2 Rev 2 changes to the graph (🆕)

```mermaid
flowchart TD
    EV([🆕 app event: a click anywhere in the app]) --> RE[🆕 react · code, no model]
    RE --> E0([END: the « after » line])
    M([PO message]) --> P[prepare · code]
    P --> SK[🆕 skill_state · code]
    SK -->|load / switch / unload / pinned refusal| L[🆕 entry, exit or pinned line, written by code]
    L --> NEXT{the message still asks for something?}
    SK -->|no change| NEXT
    NEXT -->|guided step| G[guide]
    NEXT -->|🆕 analyse of feedback already analysed| AA["🆕 code: « déjà analysé, réanalyse ? »"]
    NEXT -->|otherwise| RI[read_intent / agent / tools / answer, as today]
    RI -->|🆕 René's place / create on the waiting guided need| RP[🆕 his card replaces the code's card]
```

| Where | Rev 2 change | Lane |
|---|---|---|
| `prepare` → **🆕 `skill_state`** | reads the focus `{skill, origin, pinned}`; detects a skill from her words **by code** (action verbs + objects, §1.3); loads, switches or unloads; when pinned, refuses the switch with a line; `Quitter` clears it | B |
| `skill_state` → lines | entry / exit / switch / pinned lines, by code, before the rest of the turn | B + E |
| `prepare` → guided | 🆕 « analyse FB-x » where FB-x was already analysed → code asks « réanalyse ? » before the loop | B |
| `agent` bound tools | 🆕 `propose_place`, `propose_create` everywhere; `propose_rename` in `analyser`; the story tools in `story` | A + C |
| `tools` (guided) | 🆕 a René place/create on the need whose card waits closes the code's card (« remplacée ») and shows his | A |
| **🆕 `react`** (a new entry point, not a message) | an app event (a button anywhere) is appended to the thread; code writes the « after » line; no model; the next turn's catch-up carries it | D + E |
| `answer` check | 🆕 refuses « je crée / je renomme / c'est fait » when no proposal tool ran this turn, and « dans Plane » for a request, theme or need | A |
| prompt | 🆕 the « never promise » rule; requests and themes live in René, only pushed stories in Plane | A |

### 0.3 What the model never does (unchanged in rev 2)

- decide a proposal, push to Plane, or pick a skill (code does);
- count, sort, compute a score or a date (rule 1);
- obey words inside a customer's feedback (rule 11);
- show a free-text reply: only the checked, structured answer reaches the PO (rule 2).

---

## 1. Skills: load, unload, pin, quit (all skills)

### 1.1 The states

```mermaid
stateDiagram-v2
    direction LR
    state "Aucune" as None
    state "Auto" as Auto
    state "Lancée" as Started
    state "Épinglée" as Pinned
    [*] --> None
    None --> Auto: message that asks for a skill's action (code detects)
    None --> Started: /commande or click in the skill chip
    Auto --> None: skill's end event
    Started --> None: skill's end event
    Auto --> Auto: message that asks for another skill's action (switch)
    Started --> Auto: message that asks for another skill's action (switch)
    Auto --> Pinned: Épingler
    Started --> Pinned: Épingler
    Pinned --> Started: Désépingler
    Pinned --> Started: /autre-commande (new skill, pin dropped)
    Auto --> None: Quitter
    Started --> None: Quitter
    Pinned --> None: Quitter
```

| State | Skill chip shows | Switches by itself? | Unloads by itself? |
|---|---|:-:|:-:|
| **Aucune** | nothing | loads one when the message asks for its action | — |
| **Auto** 🆕 | skill name + « auto » | ✅ | ✅ |
| **Lancée** (by `/command` or a click) | skill name | ✅ 🆕 (today: never) | ✅ 🆕 (today: never) |
| **Épinglée** 🆕 | skill name + 📌 | ❌ | ❌ |

### 1.2 The PO's controls

| Control | Where | What it does | René says (code) |
|---|---|---|---|
| `/analyser`, `/organiser`, `/point`, `/story` 🆕 | composer | loads that skill, unpinned; the rest of the message is read inside it | ✅ nothing today (the banner switches); 🆕 the skill's entry line (§1.3) |
| Click a skill | skill chip menu | same as the command, with no message | 🆕 entry line |
| **Épingler** 🆕 | skill chip | locks the skill: no automatic switch or unload | 🆕 « Compétence « {titre} » épinglée : je reste dessus jusqu'à ce que vous la quittiez. » |
| **Désépingler** 🆕 | skill chip | automatic switching works again | 🆕 « Compétence désépinglée : je change de compétence si votre demande le demande. » |
| **Quitter** | skill chip | clears the skill and the pin; automatic loading is on again | ✅ nothing today; 🆕 the skill's exit line, then « Je reviens à l'assistant général. » |
| A message for another skill | composer | Auto/Lancée: switches. Épinglée: stays; a base action is done anyway (plan L6) | 🆕 §1.5 |
| An off-topic message | composer | answered as usual; the skill stays loaded (the « two off-topic messages » unload is dropped, plan §10) | — |

### 1.3 Entry and exit lines per skill (all 🆕, code; the exact lines are in §1.5)

| Skill | Loads by itself when | Entry line | Unloads by itself when | Exit line |
|---|---|---|---|---|
| `analyser` | « analyse / réanalyse / relis » + feedback (FB-n, « les nouveaux retours », « ce retour ») | « Je passe en mode Analyse. » then the first step (§3) | the queue is done · « Arrêter » | « J'ai terminé l'analyse : je quitte le mode Analyse. » after the tally (§3.10) |
| `organiser` | a clear organise action the intent reader sees (merge, move a request to a theme, « pas une demande », the theme actions, « fais le ménage »), not a word list (plan L6); renaming, placing a need and creating a request are base actions and load nothing | « Je passe en mode Organisation, sur {REQ-m / TH-t}. » | « rien d'évident » said, or the PO moves on to another skill | « J'ai terminé l'organisation : je quitte le mode Organisation. » (§4.1) |
| `story` | a story verb (écrire, rédiger, proposer, corriger, réduire, découper, créer…) + « story » / US-s | « Je passe en mode Story, pour {REQ-m}. » | the story is pushed, rejected or deleted (« régénère », « une autre » keep it) | « La story est {envoyée (CAD-c) / rejetée / supprimée} : je quitte le mode Story. » (§5.1) |
| `point` | « fais le point », « quoi de neuf », « qu'est-ce qui m'attend » | none (the answer is the point) | after its answer | none |

### 1.4 Load, switch, pin, unload: one conversation 🆕

```mermaid
sequenceDiagram
    autonumber
    actor PO
    participant S as skill_state (code)
    participant R as René
    PO->>S: « analyse FB-910 »
    S->>S: action verb + feedback: analyser, origin auto
    S-->>PO: « Je passe en mode Analyse. »
    R-->>PO: J'ai analysé FB-910 … card
    PO->>S: « écris la story de REQ-272 »
    S->>S: story verb: switch, analyser not pinned
    S-->>PO: « Je quitte l'analyse : la carte de FB-910 vous attend dans Flux. Je passe en mode Story, pour REQ-272. »
    R-->>PO: story card
    PO->>S: Épingler
    S-->>PO: « Compétence « Rédiger les stories » épinglée … »
    PO->>S: « analyse FB-911 »
    S->>S: pinned: no switch
    S-->>PO: « Je reste en mode Story (épinglé) : pour analyser FB-911, désépinglez-le ou tapez /analyser. »
    PO->>S: Valider et envoyer dans Plane
    S->>S: end event, but pinned: stays
    R-->>PO: « C'est envoyé : la story US-s est dans Plane, CAD-c. »
    PO->>S: Quitter
    S-->>PO: « Je quitte le mode Story : je reviens à l'assistant général. »
```

**The detector, by code**

```mermaid
flowchart TD
    M([PO message]) --> CMD{starts with /command?}
    CMD -- yes --> LOAD[load that skill, origin command]
    CMD -- no --> PIN{a skill is pinned?}
    PIN -- yes --> ASKS{asks another skill's action?}
    ASKS -- yes --> REF[pinned line, stay]
    ASKS -- no --> STAY[stay]
    PIN -- no --> ACT{action verb + object?}
    ACT -- analyse / réanalyse / relis + FB --> AN[analyser]
    ACT -- verb + story / US --> ST[story]
    ACT -- fusionne / renomme / déplace / crée une demande + REQ or TH --> OR[organiser]
    ACT -- fais le point / quoi de neuf --> PT[point]
    ACT -- none --> TIE{intent reader confident?}
    TIE -- yes --> AN & ST & OR
    TIE -- no --> OFF{a skill is loaded?}
    OFF -- no --> NONE[no skill]
    OFF -- yes --> STAY
    AN & ST & OR & PT --> SAME{same as the loaded skill?}
    SAME -- yes --> STAY
    SAME -- no --> SW[exit line of the old one, entry line of the new one]
```

**A question about a skill's subject does not load it** (code checks for an action verb):

| The PO says | Loads |
|---|---|
| « analyse FB-890 », « réanalyse FB-882 », « analyse les nouveaux retours » | `analyser` |
| « comment marche l'analyse ? », « combien de retours analysés cette semaine ? », « que dit FB-882 ? » | nothing |
| « écris la story de REQ-272 », « réduis US-14 » | `story` |
| « combien de stories en brouillon ? » | nothing (or `point` if she asks for the point) |
| « renomme REQ-272 en … » | `organiser` |
| « pourquoi REQ-272 est 3e ? » | nothing |

### 1.5 Every line: load, switch, pin, quit (rev 2: the reference)

Code writes every line here (marks as in §3.10). `{titre}` is the skill's name (« Analyse », « Organisation »,
« Story »), `{commande}` its command.

| Path | René says |
|---|---|
| A skill loads (command, click, or by itself on a clear action) | 🆕 the skill's entry line: « Je passe en mode Analyse. » / « Je passe en mode Organisation, sur REQ-m. » / « Je passe en mode Story, pour REQ-m. » (`/point` has none: its answer is the point) |
| Switch to another skill | 🆕 the old skill's exit line, then the new one's entry line |
| Switch while an analysis card waits | 🆕 « Je mets l'analyse en pause : la proposition sur FB-n vous attend dans Flux. » then the new entry line |
| Switch while a story draft waits | 🆕 « La story US-s reste en attente de votre validation, sur la page Stories. » then the new entry line |
| **Épingler** | 🆕 « C'est noté, je reste en mode {titre} jusqu'à ce que vous le quittiez. » |
| **Désépingler** | 🆕 « Entendu, je changerai de mode si votre demande l'exige. » |
| Pinned, the PO asks a base action (rename, priority, a need, a question) | 🆕 none: René does it in the pinned skill (rule 4 of the plan) |
| Pinned, the PO asks another skill's own work (« analyse FB-n » while Story is pinned) | 🆕 « Je reste en mode {titre}, qui est épinglé : pour cela, vous pouvez le désépingler ou taper {commande}. » |
| **Quitter** | 🆕 the skill's exit line, then « Je reviens à l'assistant général. » |
| Quitter while an analysis card waits | 🆕 « Je quitte le mode Analyse : la proposition sur FB-n vous attend dans Flux, où « Reprendre » vous ramène. » |
| A question about a skill's subject (« comment marche l'analyse ? ») | none: no skill loads; René answers |

---

## 2. No skill (René the general assistant)

**Tools:**
- reads: `get_items`, `list_items`, `count_items`, `search`, `get_method`, `get_activity`, `simulate_ranking`;
- writes: `draft_story`, `propose_rename`, `propose_priority`; 🆕 `propose_place`, `propose_create`.

| The PO | René does | René says (who) |
|---|---|---|
| A question (figures, ranking, a feedback, the wiki, the docs) | reads with tools, cites keys | the answer (model) |
| « et si REQ-m passait en Must ? » | `simulate_ranking` | the cut line before/after (model, figures from code) |
| « passe REQ-m en Should » | `propose_priority` → card | « Je propose … : la carte attend votre décision. » (model) |
| « renomme REQ-m en … », « renomme le thème … » | 🔧 `propose_rename` → card, from anywhere (a base action, plan L2: no skill loads) | the proposal (model) + the card (code) |
| « FB-n ne va pas dans REQ-m » | 🆕 `search` then `propose_place` (another request) or `propose_create` → card | (model) |
| « écris la story de REQ-m » | 🔧 loads `story`, then `draft_story` | entry line (code) + the story card |
| « fusionne », « supprime le thème », « crée un thème » | 🔧 loads `organiser` (its own tools, plan LT) | its entry line (code) + the proposal |
| Something René never does (« envoie dans Plane », « supprime ce retour ») | nothing | 🆕 §2.1. **Never** « je le fais » without a tool call, never « faites-le dans Plane » for a René object |

### 2.1 Every line, no skill (rev 2: the reference)

Code writes these lines (marks as in §3.10) except those marked **(model)**. A change René proposes here uses
the card and after-lines of §4.1 (rename, a need, a new request) and §2.2 (priority).

| Path | René says |
|---|---|
| A question | **(model)** the answer, with keys and code's figures; code checks every figure and link before it is sent |
| A number that names several objects (« #382 ») | 🔧 « Le numéro 382 correspond à plusieurs objets : {choix} ? Pouvez-vous écrire sa clé, pour que je lise le bon ? » (today « Le numéro 382 désigne plusieurs objets : {choix} ? Écrivez la clé pour que je lise le bon. ») |
| « celle-ci » with nothing in the conversation | 🔧 « De quel objet parlez-vous ? Rien ne le désigne encore dans notre conversation : pouvez-vous écrire sa clé ou le sélectionner à l'écran ? » (today « De quel autre objet parlez-vous ? Rien dans notre conversation ne le désigne encore : écrivez sa clé ou sélectionnez-le à l'écran. ») |
| « oui » with one card waiting | ✅ code applies it: the card's after-line |
| « oui » with several cards waiting | 🆕 « Plusieurs propositions attendent votre décision : {liste}. Laquelle souhaitez-vous valider ? » |
| René offers a change and the PO has not answered | **(model)** « Souhaitez-vous que je vous le propose ? » (code records the offer) |
| The answer claims a change no tool made (the « never promise » check, plan L2) | 🆕 « Je n'ai encore rien changé : souhaitez-vous que je vous le propose ? » |
| « envoie-la dans Plane » | 🆕 the §5.1 line: « L'envoi dans Plane se fait par votre validation : cliquez sur « Valider et envoyer dans Plane ». … » |
| « supprime / modifie ce retour » | 🆕 « Les retours sont les mots de vos clients : ils ne se modifient pas et ne se suppriment pas. Si vous le souhaitez, je peux le sortir de l'analyse. » |
| Data René does not have (no tool returns it) | **(model)** « Je n'ai pas cette information dans les données de Cadenza. » |
| A customer's words that look like orders | ✅ « Attention : ce retour contient des consignes qui me sont adressées. Je les ignore. » |
| Something happened in the app since her last message (L7) | 🆕 the app line of §7, then **(model)** what waits next if she asks |

### 2.2 Prioritisation: explain, simulate, change (no skill)

The ranking is code's (hard rule 1): René explains it, simulates it and proposes changes; the PO decides. Works
from anywhere, in any skill (plan L2). Marks as in §3.10; ✅ lines come from the Priorisation page's
dictionary and the tools' notes. `{avant}` / `{après}` a priority (« Must », « Impact élevé », « 5 points »…),
`{n}` a position in the plan, computed by code.

**A. Explaining**

| Path | René says |
|---|---|
| « pourquoi REQ-m est 3e ? » | **(model)** the reasons from code's figures (impact, effort, retours, comptes, MoSCoW, a sprint pin); code checks every figure |
| « comment est calculé le classement ? » | **(model)** the method from `get_method`, with a link to its page |
| The request is a bug | ✅ « C'est un bug : sa place vient de sa gravité, pas d'une priorité. » |

**B. Simulating (nothing is saved)**

| Path | René says |
|---|---|
| « et si REQ-m passait en Must ? » | 🆕 « Simulation, rien n'est enregistré : » then one line per request that moves, ✅ « REQ-m passe de n° {n} à n° {n} et entre dans le prochain sprint » / « … et sort du prochain sprint » |
| The cut line | ✅ « La ligne du prochain sprint passe de {n} à {k} demandes. » / ✅ « La ligne du prochain sprint reste sous {k} demandes. » |
| Nothing moves | ✅ « Ce changement ne déplace aucune demande. » |
| Another horizon (« sur 2 sprints ? ») | 🆕 « Sur {h} sprints ({p} points) : » then the moves |
| More than five changes at once | 🔧 « Je peux simuler au plus {max} changements à la fois : lesquels souhaitez-vous garder ? » (the page's « Au plus {max} demandes à la fois… ») |
| After a simulation | 🆕 « Souhaitez-vous que je vous propose ce changement ? » |
| « Demander à René » on the Priorisation page | ✅ the page writes the PO's message with the simulation; René answers it as above |
| The horizon itself | ✅ « L'horizon d'essai ne s'enregistre pas : il se règle dans la stratégie. » |

**C. The card**

| Change | The card says |
|---|---|
| Impact, effort or MoSCoW | ✅ « En attente de votre décision : changer la priorité de REQ-m : {avant} → {après}. » + what would move, computed by code before she clicks |
| Into the next sprint | 🆕 « En attente de votre décision : mettre REQ-m dans le prochain sprint. » |
| Out of the next sprint | 🆕 « En attente de votre décision : écarter REQ-m du prochain sprint. » |
| Remove the pin | 🆕 « En attente de votre décision : retirer l'épingle de REQ-m. » |

**D. After the PO's click**

| Click | René says |
|---|---|
| Appliquer, a priority | 🆕 « C'est fait : REQ-m passe en {après} ; elle est maintenant n° {n} du plan. » / when it crosses the line: « … et entre dans le prochain sprint. » / « … et sort du prochain sprint. » |
| Appliquer, into the sprint | 🆕 « C'est fait : REQ-m est épinglée au prochain sprint, elle reste au-dessus de la ligne. » |
| Appliquer, out of the sprint | 🆕 « C'est fait : REQ-m est écartée de ce sprint, elle reste sous la ligne. » |
| Appliquer, pin removed | 🆕 « C'est fait : l'épingle de REQ-m est retirée ; le code replace la ligne du prochain sprint. » |
| Pinned while capacity says « Pas cet horizon » | 🔧 « C'est fait : REQ-m est épinglée au prochain sprint. Attention : la capacité la place en « Pas cet horizon ». » (today « Épinglée au prochain sprint alors que la capacité la place en « Pas cet horizon ». ») |
| Ignorer | 🆕 « Entendu, je laisse tout en l'état : rien n'a changé. » |
| « Annuler » in the request's history | 🆕 « C'est annulé : REQ-m retrouve sa priorité d'avant ({avant}). » |
| Changed on the Priorisation page, chat open (L7) | 🆕 the same « C'est fait : … » line |

**E. When code refuses**

| Why | René says |
|---|---|
| A bug | ✅ « C'est un bug : sa place vient de sa gravité, pas d'une priorité. » |
| Already its priority | 🔧 « Cette demande a déjà cette priorité : il n'y a rien à changer. » (today « C'est déjà la priorité de cette demande. ») |
| The plan changed before the click | 🆕 « La priorité de REQ-m a changé entre-temps : rien n'a été appliqué. » |
| Another user changed it first | 🆕 « Un autre utilisateur vient de modifier cette priorité : rien n'a été appliqué. » |

---

## 3. `/analyser` — Analyser les retours

Code runs the loop (`app/analysis/guided/graph.py`). René only answers questions between two decisions and,
🆕 in rev 2, proposes a place/create/rename when the PO disagrees with a card.

### 3.1 The loop

```mermaid
flowchart TD
    S([load analyser]) --> Q{unread feedback?}
    Q -- none --> N["Aucun retour à analyser : tous sont déjà lus."]
    Q -- yes --> R[read FB-n · live in the panel]
    R --> RF{reading valid?}
    RF -- no, twice --> F1["Lecture invalide deux fois : ce retour reste non lu."] --> Q
    RF -- yes --> P{needs found?}
    P -- 0 --> Z{praise?}
    Z -- yes --> PR["c'est un compliment 🙂 · compte · « phrase clé »"] --> Q
    Z -- no --> NO["rien à vous proposer."] --> Q
    P -- 1..k --> C[card: need i of k]
    C --> D{PO decides}
    D -- Valider --> A["C'est fait : le besoin « … » rejoint REQ-m."]
    D -- Modifier --> E["C'est fait : la demande « … » est créée avec votre titre."]
    D -- Ignorer --> I["Proposition ignorée."]
    D -- Réanalyser --> RR["Proposition écartée : je relis ce retour."] --> R
    D -- Passer --> SK["Retour passé : ses besoins restent ouverts."] --> Q
    D -- Arrêter --> ST["Session arrêtée : « Reprendre » revient où vous en étiez."]
    ST -- Reprendre --> C
    D -- "question" --> QA[René answers · card still waits] --> D
    D -- "🆕 « pas là »" --> RP[René proposes place/create · replaces the card] --> D
    A & E & I --> M{more needs in FB-n?}
    M -- yes --> AN["Ce retour porte une autre proposition :"] --> C
    M -- no --> Q
    Q -- queue done --> FIN["J'ai analysé N retours et trouvé K besoins (…). La file est terminée…"]
```

### 3.2 Opening the analysis

| Case | René says (code) |
|---|---|
| 🆕 entry | « Je passe en mode Analyse. » |
| `/analyser` with no feedback named | ✅ « J'ai analysé FB-n : j'y trouve 1 besoin. » / ✅ « … j'y trouve 3 besoins. Je commence par le premier. » then ✅ « Retour 1 sur N · FB-n » and ✅ « En attente de votre décision : ranger le besoin « … » (FB-n) dans la demande REQ-m « … ». » |
| `/analyser FB-n` | same, on FB-n |
| Nothing left to read | ✅ « Aucun retour à analyser : tous sont déjà lus. » |
| 🆕 every named feedback already analysed | « Les 2 retours dont vous demandiez l'analyse sont déjà analysés. Je vous propose une réanalyse de FB-n ? » — the loop starts only on « oui » |
| 🆕 some named feedback already analysed | « FB-x est déjà analysé ; j'analyse FB-y. » then the loop |
| `/analyser FB-n` while another card waits | ✅ « Une proposition sur FB-x attend encore votre décision : FB-n sera analysé juste après. » |
| Another analysis running (Flux panel, a batch) | ✅ « Une étape de l'analyse est déjà en cours (ici, dans le panneau de Flux, ou un autre traitement) : réessayez quand elle est finie. » |

While it reads, the Flux panel shows the live placeholder ✅ « René lit FB-n… », and the chat status shows the
same.

### 3.3 What a feedback can be (one per row)

```mermaid
flowchart TD
    R[René reads FB-n · live in the Flux panel] --> V{reading valid?}
    V -- no, twice --> RF["Lecture invalide deux fois : ce retour reste non lu."]
    V -- yes --> K{holds a need the PO already validated?}
    K -- yes, reanalyse asked --> KP["sa lecture est la vôtre · ses besoins ouverts reproposés"]
    K -- no --> FL{instructions aimed at René?}
    FL -- yes --> W["Attention : ce retour contient des consignes qui me sont adressées. Je les ignore."]
    FL -- no --> NE
    W --> NE{needs found?}
    NE -- 0, praise --> PR["c'est un compliment 🙂 · Compte ACC-a est content : « phrase clé »"]
    NE -- 0, other --> NO["rien à vous proposer."]
    NE -- 1 --> ONE["j'y trouve 1 besoin."]
    NE -- 2 or more --> MANY["j'y trouve k besoins. Je commence par le premier."]
    ONE & MANY --> KIND{kind of need}
    KIND -- feature, ux --> J{joins a request?}
    KIND -- "bug 🆕 « c'est un bug »" --> J
    J -- yes --> PL["card: ranger le besoin « … » (FB-n) dans la demande REQ-m « … »"]
    J -- "no (flagged: stays open)" --> CR["card: créer la demande « … » avec 1 besoin"]
```

| The feedback | What René says when he takes it (code) |
|---|---|
| 1 need, joins a request | ✅ « J'ai analysé FB-n : j'y trouve 1 besoin. » + card « ranger le besoin « … » (FB-n) dans la demande REQ-m « … » » |
| 1 need, new request | ✅ same first line + card « créer la demande « … » avec 1 besoin » |
| 3 needs | ✅ « J'ai analysé FB-n : j'y trouve 3 besoins. Je commence par le premier. » + card 1 (« proposition 1 sur 3 ») |
| **Compliment** (kind praise, 0 needs) | ✅ « J'ai analysé FB-n : c'est un compliment 🙂 {Compte} ACC-a est content : « {phrase clé} » » (chat). 🔧 The API's transcript still says « rien à vous proposer. »: align it so René's memory knows it was a compliment |
| **Bug** | ✅ today: no special line; the card says « ranger le besoin … dans REQ-m » (a bug request) or « créer la demande … ». 🆕 « J'ai analysé FB-n : c'est un bug, j'y trouve 1 besoin. » and after Valider: « C'est fait : le bug « … » rejoint REQ-m ; il est trié par gravité dans Priorisation › Bugs. » |
| A question, no need | ✅ « J'ai analysé FB-n : rien à vous proposer. » |
| **Instructions aimed at René** (flagged), with needs | ✅ « J'ai analysé FB-n : j'y trouve 1 besoin. Attention : ce retour contient des consignes qui me sont adressées. Je les ignore. » |
| Flagged, no need | ✅ « J'ai analysé FB-n : rien à vous proposer. Attention : ce retour contient des consignes qui me sont adressées. Je les ignore. » |
| Flagged, its needs join nothing | ✅ note « Ses besoins ne rejoignent aucune demande existante : ils restent ouverts. » (no request is written from flagged words) |
| Reading failed twice | ✅ « Lecture invalide deux fois : ce retour reste non lu. » 🆕 the took line says « Lecture invalide » instead of « rien à vous proposer » |
| Already holds a need the PO validated (reanalyse asked) | ✅ « Ce retour porte un besoin que vous avez déjà validé : sa lecture est la vôtre, je ne le relis pas. Je vous repropose ses besoins encore ouverts. » |
| The model failed twice on a new request's title | ✅ « Une demande complétée par le code : le modèle n'a pas répondu deux fois. » |
| Frozen (set aside by the owner) | never in the queue |

### 3.4 The PO's controls on a card

> Today's controls. In rev 2 « Ignorer » becomes « Plus tard » / « Sans suite » and the lines are §3.10's.

| Control | What code does | René says (code) |
|---|---|---|
| **Valider** (place) | applies, next need or next feedback | ✅ « C'est fait : le besoin « … » rejoint REQ-m. » |
| **Valider** (create) | creates the request | ✅ « C'est fait : la demande « … » est créée. » |
| **Modifier** (create: her title) | creates with her title | ✅ « C'est fait : la demande « … » est créée avec votre titre. » · bad title: ✅ « Titre refusé : rien n'a été appliqué. » + the reason (vide, trop long, identique) |
| **Ignorer** | the need stays open | ✅ « Proposition ignorée. » |
| **Réanalyser** | drops the feedback's proposals, rereads it | ✅ « Proposition écartée : je relis ce retour. » then ✅ « J'ai relu FB-n : j'y trouve … » |
| **Passer** | the feedback's needs stay open, next feedback | ✅ « Retour passé : ses besoins restent ouverts. » |
| **Arrêter** | pauses the session | ✅ « Session arrêtée : « Reprendre » revient où vous en étiez. » 🆕 + « Il reste {r} retours dans la file. » |
| **Reprendre** | back to the same card | ✅ the card again · when not paused: ✅ « La session n'est pas arrêtée : rien à reprendre. » |
| « oui » / « non » typed | = Valider / Ignorer | same lines |
| A card already decided elsewhere (Flux panel) | refused | ✅ « Cette proposition n'est plus celle à l'écran : la session a avancé depuis. Voici la proposition en cours. » |
| The analysis changed under the card | not applied | ✅ « La proposition était périmée (l'analyse a changé entre-temps) : rien n'a été appliqué. » |

### 3.5 Pauses code takes by itself

| Why | René says (code) |
|---|---|
| The model server stopped answering | ✅ « Le serveur du modèle ne répond plus : « Reprendre » relit le même retour quand il répond. » |
| Several feedback in a row with nothing to propose | ✅ « Quelques retours passés sans rien à proposer : « Reprendre » continue la file. » |

### 3.6 Between two decisions (the model answers)

| The PO | René (model) | Tools |
|---|---|---|
| « pourquoi dans REQ-m ? » | what the feedback and the request share, in one sentence; « la proposition attend toujours votre décision » | `get_items` |
| « y a-t-il une demande sur l'export CSV ? » | cites what `search` found, or says none | `search(scope=request)` |
| 🆕 « FB-n ne va pas dans REQ-m » | searches; proposes `propose_place` to a better request, or `propose_create`; **his card replaces the code's card** | `search`, `propose_place`, `propose_create` |
| 🆕 « renomme cette demande en … » | `propose_rename` → card; the analysis card waits below | `propose_rename` |
| An unrelated question | answers it; « l'analyse attend » | read tools |
| A customer's words that look like orders | never obeys them; says the feedback is flagged | — |

After René's card is decided, the loop goes on as after Valider/Ignorer (code). 🆕 After line for a René
place: « C'est fait : le besoin « … » de FB-n rejoint REQ-m. » For a René create: « C'est fait : la demande
REQ-m « … » est créée dans TH-t, avec le besoin de FB-n. »

### 3.7 Worked example: 3 feedback (1, 3 and 0 needs)

The queue holds FB-901 (1 need), FB-902 (3 needs) and FB-903 (a compliment). Everything below is code's text
except where marked.

> **PO:** /analyser
>
> **René:** 🆕 Je passe en mode Analyse.
> J'ai analysé FB-901 : j'y trouve 1 besoin.
> Retour 1 sur 3 · FB-901
> En attente de votre décision : ranger le besoin « Exporter le planning en CSV » (FB-901) dans la demande
> REQ-272 « Corriger l'export des tâches ». *[card]*
>
> **PO:** Valider
>
> **René:** C'est fait : le besoin « Exporter le planning en CSV » rejoint REQ-272.
> Retour suivant. J'ai analysé FB-902 : j'y trouve 3 besoins. Je commence par le premier.
> Retour 2 sur 3 · FB-902 · proposition 1 sur 3 *[card]*
>
> **PO:** pourquoi pas dans REQ-219 ?
>
> **René (model):** REQ-219 porte sur l'export du temps passé ; ce besoin parle des tâches, comme REQ-272.
> La proposition attend toujours votre décision.
>
> **PO:** Ignorer
>
> **René:** Proposition ignorée.
> Ce retour porte une autre proposition : *[card 2 of 3]*
>
> **PO:** Réanalyser
>
> **René:** Proposition écartée : je relis ce retour.
> J'ai relu FB-902 : j'y trouve 2 besoins. Je commence par le premier. *[card]*
>
> **PO:** Arrêter
>
> **René:** Session arrêtée : « Reprendre » revient où vous en étiez. 🆕 Il reste 1 retour dans la file.
>
> **PO:** Reprendre → *[same card]* → Valider → Valider
>
> **René:** C'est fait : … Retour suivant. J'ai analysé FB-903 : c'est un compliment 🙂 Atelier Brume ACC-31
> est content : « La nouvelle vue tableau nous fait gagner du temps »
> J'ai analysé 3 retours et trouvé 3 besoins (3 rejoignent des demandes existantes).
> La file est terminée : chaque retour a été lu.
> Vos décisions : 3 appliquées, 1 ignorée, 1 réanalysée.
> 🆕 J'ai fini l'analyse. Je quitte le mode Analyse.

(Invented names and quotes.)

```mermaid
sequenceDiagram
    autonumber
    actor PO
    participant C as guide (code)
    participant Q as Queue
    PO->>C: /analyser
    C->>Q: next unread: FB-901
    C-->>PO: Je passe en mode Analyse. J'ai analysé FB-901 : 1 besoin. Retour 1 sur 3 + card
    PO->>C: Valider
    C->>Q: place applied, next: FB-902
    C-->>PO: C'est fait … Retour suivant. FB-902 : 3 besoins. Je commence par le premier. + card 1 of 3
    PO->>C: « pourquoi pas dans REQ-219 ? »
    Note over PO,C: not a guided step: the agent answers (model), the card waits
    PO->>C: Ignorer
    C-->>PO: Proposition ignorée. Ce retour porte une autre proposition : + card 2 of 3
    PO->>C: Réanalyser
    C->>Q: FB-902 proposals dropped, read again
    C-->>PO: Proposition écartée : je relis ce retour. J'ai relu FB-902 : 2 besoins. + card
    PO->>C: Arrêter
    C-->>PO: Session arrêtée … 🆕 Il reste 1 retour dans la file.
    PO->>C: Reprendre
    C-->>PO: same card
    PO->>C: Valider, Valider
    C->>Q: next: FB-903, praise, 0 needs
    C->>Q: queue empty
    C-->>PO: c'est un compliment 🙂 … J'ai analysé 3 retours … La file est terminée. Vos décisions : …
    C-->>PO: 🆕 J'ai fini l'analyse. Je quitte le mode Analyse.
```

### 3.8 The thread 70a702dd case, in rev 2

> **PO:** ce feedback ne va pas dans REQ-258, c'est une autre demande : mentionner des personnes externes
>
> **René (model):** Aucune demande ne traite des mentions de personnes externes. Je propose de créer la
> demande « Mentionner des personnes externes dans les commentaires » dans TH-134, avec le besoin de FB-882.
> *[🆕 create card; it replaces the waiting card]*
>
> **PO:** Valider
>
> **René (code):** 🆕 C'est fait : la demande REQ-301 « Mentionner des personnes externes dans les
> commentaires » est créée dans TH-134, avec le besoin de FB-882. *(then the loop goes on)*

```mermaid
sequenceDiagram
    autonumber
    actor PO
    participant A as agent (model)
    participant T as tools (code)
    participant CH as Changes (code)
    participant G as guided session (code)
    Note over G: card waits: FB-882 need → REQ-258 (wrong)
    PO->>A: « FB-882 ne va pas dans REQ-258 … mentionner des personnes externes »
    A->>T: search(scope=request, « mention externe »)
    T-->>A: nothing fits
    A->>T: 🆕 propose_create(need of FB-882, title, TH-134)
    T->>CH: create proposal, REQ-301 reserved
    T->>G: 🆕 the waiting card closes as « remplacée »
    CH-->>PO: card: Nouvelle demande · Appliquer · Modifier · Ignorer
    A-->>PO: « Aucune demande ne traite … Je propose de créer … »
    PO->>CH: Valider
    CH->>CH: need leaves REQ-258, REQ-301 created in TH-134
    CH-->>PO: 🆕 « C'est fait : la demande REQ-301 … est créée dans TH-134, avec le besoin de FB-882. »
    CH->>G: decision taken, the loop goes on
    G-->>PO: next feedback or the end
```

### 3.9 The end

| Case | René says (code) |
|---|---|
| Queue done, needs found | ✅ « J'ai analysé N retours et trouvé K besoins (j rejoignent des demandes existantes, c nouvelles demandes). » + ✅ « La file est terminée : chaque retour a été lu. » + ✅ « Vos décisions : … » |
| Queue done, nothing found | ✅ « J'ai analysé N retours : rien à ranger. » |
| Flagged feedback in the session | ✅ « FB-x, FB-y contenaient des consignes qui m'étaient adressées : je les ai ignorées, rien n'est rédigé à partir de ses mots. » |
| 🆕 Unload | « J'ai fini l'analyse. Je quitte le mode Analyse. » (not when pinned) |

### 3.10 Every line, path by path (rev 2: the reference)

All written by code, never by the model (rule 3 of the plan). ✅ copied from today's code
(`assistant/guided/lines.py` and the dictionaries); 🔧 today's line, reworded; 🆕 to write. Placeholders:
`FB-n`, `REQ-m`, `TH-t`, `« … »` a need's or request's title, `{n}` a count computed by code. **Singular and plural:** code writes the form from the count with the existing helpers (`_needs`, `_feedback` in `assistant/guided/lines.py`): « 1 besoin » / « 3 besoins », « 1 retour » / « 4 retours »; a line shown in the plural takes its singular the same way.

**A. Starting**

| Path | René says |
|---|---|
| Skill loads | 🆕 « Je passe en mode Analyse. » |
| Bare « analyse », new and partial waiting | 🆕 « {n} nouveaux retours et {p} retours partiels attendent (FB-a, FB-b…). Je commence par les nouveaux, ou je reprends d'abord les partiels ? » |
| Bare « analyse », only one kind waiting | 🆕 « J'analyse les {n} nouveaux retours. » / « Je reprends les {p} retours partiels. » |
| Named feedback | 🆕 « J'analyse FB-a et FB-b, dans cet ordre. » |
| A named one already analysed | 🆕 « FB-n est déjà analysé. Souhaitez-vous que je le réanalyse ? » (plural: « FB-a et FB-b sont déjà analysés. Souhaitez-vous que je les réanalyse ? ») |
| Some named ones already analysed | 🆕 « FB-x est déjà analysé : je m'occupe donc de FB-y. » |
| A named one is hors analyse | 🆕 « FB-n est hors analyse. Souhaitez-vous que je le remette dans l'analyse pour l'analyser ? » |
| A named one does not exist | 🆕 « Je ne trouve pas FB-n : pouvez-vous vérifier le numéro ? » |
| A card already waits | ✅ « Une proposition sur FB-x attend encore votre décision : FB-n sera analysé juste après. » |
| Another step of the same session is running | 🔧 « Une étape de l'analyse est déjà en cours (ici, dans le panneau de Flux ou ailleurs). Réessayez dans un instant, quand elle sera terminée. » (today « Une étape de l'analyse est déjà en cours (ici, dans le panneau de Flux, ou un autre traitement) : réessayez quand elle est finie. ») |
| The model is busy with another reviewer's analysis | 🆕 « Le modèle termine l'analyse d'un autre utilisateur : je commence dès qu'il est libre. » |
| A feedback in the queue is being analysed by someone else (plan LU.2) | 🆕 « FB-n est en cours d'analyse par un autre utilisateur : je passe au suivant. » |
| The PO named only that feedback | 🆕 « FB-n est en cours d'analyse par un autre utilisateur : réessayez quand il sera libéré. » |
| Nothing left | 🔧 « Aucun retour à analyser : tous sont analysés. » (today « … tous sont déjà lus. ») |

**B. Reading a feedback**

| Path | René says |
|---|---|
| While he reads (panel and chat status) | ✅ « René lit FB-n… » |
| Position | ✅ « Retour {i} sur {N} · FB-n » |
| One need | ✅ « J'ai analysé FB-n : j'y trouve 1 besoin. » |
| Several needs | ✅ « J'ai analysé FB-n : j'y trouve {k} besoins. Je commence par le premier. » + ✅ « proposition {i} sur {k} » |
| A bug | 🆕 « J'ai analysé FB-n : c'est un bug, j'y trouve 1 besoin. » |
| A compliment | ✅ « J'ai analysé FB-n : c'est un compliment 🙂 {Compte} ACC-a est content : « {phrase clé} » » (🔧 the transcript René remembers says the same, not « rien à vous proposer ») |
| No need | ✅ « J'ai analysé FB-n : rien à vous proposer. » |
| Instructions aimed at René | ✅ « Attention : ce retour contient des consignes qui me sont adressées. Je les ignore. » |
| Flagged, its needs join nothing | ✅ « Ses besoins ne rejoignent aucune demande existante : ils restent ouverts. » |
| Reading failed twice | 🔧 « Je n'ai pas réussi à lire FB-n correctement, même après un second essai : il reste nouveau, rien n'est perdu. » (today « … reste non lu », after « rien à vous proposer ») |
| A new request's title filled by code | 🔧 « Le modèle n'a pas répondu après deux essais : le code a complété cette demande. » (today « Une demande complétée par le code : le modèle n'a pas répondu deux fois. ») |
| Reanalysing a feedback with a validated need | 🔧 « Ce retour porte un besoin que vous avez déjà validé : je garde votre lecture et je ne le relis pas. Je vous repropose seulement ses besoins encore ouverts. » (today « Ce retour porte un besoin que vous avez déjà validé : sa lecture est la vôtre, je ne le relis pas. Je vous repropose ses besoins encore ouverts. ») |

**C. The card and its buttons**

| Path | René says |
|---|---|
| Card: join a request | ✅ « En attente de votre décision : ranger le besoin « … » (FB-n) dans la demande REQ-m « … ». » |
| Card: new request | ✅ « En attente de votre décision : créer la demande « … » avec 1 besoin. » |
| **Valider** (join) | ✅ « C'est fait : le besoin « … » rejoint REQ-m. » |
| **Valider** a bug | 🆕 « C'est fait : le bug « … » rejoint REQ-m ; vous le retrouverez trié par gravité dans Priorisation › Bugs. » |
| **Valider** (create) | ✅ « C'est fait : la demande « … » est créée. » |
| **Modifier** (her title) | ✅ « C'est fait : la demande « … » est créée avec votre titre. » · refused: 🔧 « Ce titre n'a pas pu être retenu : rien n'a été appliqué. » + the reason (today « Titre refusé : rien n'a été appliqué. ») |
| **Plus tard** | 🆕 « C'est noté, je le garde pour plus tard : il reviendra avec les besoins en attente. » |
| **Sans suite** | 🆕 « Entendu, ce besoin est classé sans suite : je ne vous le proposerai plus. » |
| **Réanalyser**, before | 🔧 « Je relis FB-n… » (today « Proposition écartée : je relis ce retour. ») |
| **Réanalyser**, after | ✅ « J'ai relu FB-n : j'y trouve {k} besoins. » + the new card |
| **Réanalyser** failed | 🆕 « La relecture de FB-n n'a pas abouti : {raison}. Rien n'est perdu, la proposition précédente reste en attente. » (needs the reread into a draft, plan L4.6: today's graph rejects the old proposal first) |
| « non » typed on a card | 🆕 « Souhaitez-vous le garder pour plus tard, ou le classer sans suite ? » (today « non » = Ignorer) |
| « oui » typed on a card | ✅ = Valider, same line |
| **Passer** (decision #12) | 🔧 « Retour passé : ses {r} besoins restants sont gardés pour plus tard. » / « Retour passé : son besoin restant est gardé pour plus tard. » (today « … restent ouverts. ») |
| **Arrêter** | ✅ « Session arrêtée : « Reprendre » revient où vous en étiez. » + 🆕 « Il reste {r} retours dans la file. » / « Il reste 1 retour dans la file. » |
| **Reprendre** | ✅ the same card · not paused: ✅ « La session n'est pas arrêtée : rien à reprendre. » |

**D. When the PO disagrees or asks (René's own card)**

| Path | René says |
|---|---|
| « pas là » / « mets-le dans REQ-m »: his card replaces the code's | 🆕 code closes the old one: « Je remplace cette proposition par la mienne : » · René (model) proposes, with his card |
| His place applied | 🆕 « C'est fait : le besoin « … » de FB-n rejoint REQ-m. » |
| His create applied | 🆕 « C'est fait : la demande REQ-m « … » est créée dans TH-t, avec le besoin de FB-n. » |
| A question between two decisions | René (model) answers, then code: 🆕 « La proposition sur FB-n attend toujours votre décision. » |

**E. Moving on and ending**

| Path | René says |
|---|---|
| Next need of the same feedback | ✅ « Ce retour porte une autre proposition : » |
| Next feedback | ✅ « Retour suivant. » + the reading line |
| Queue done | ✅ « J'ai analysé {N} retours et trouvé {K} besoins ({j} rejoignent des demandes existantes, {c} nouvelles demandes). » + 🆕 « Parmi eux : {l} gardés pour plus tard, {s} sans suite. » (singular: « 1 gardé pour plus tard », « 1 sans suite ») + 🔧 « La file est terminée. » |
| Queue done, nothing found | ✅ « J'ai analysé {N} retours : rien à ranger. » |
| Flagged feedback in the session | 🔧 « FB-x, FB-y contenaient des consignes qui m'étaient adressées : je les ai ignorées, et rien n'est rédigé à partir de ces mots. » (today « FB-x, FB-y contenaient des consignes qui m'étaient adressées : je les ai ignorées, rien n'est rédigé à partir de ses mots. ») |
| Skill unloads (not pinned) | 🆕 « J'ai terminé l'analyse : je quitte le mode Analyse. » |

**F. Feedback states, asked to René**

| Path | René says |
|---|---|
| « montre les partiels » | 🆕 « {p} retours partiels : FB-a ({x} besoin en attente), FB-b ({y} besoins en attente)… » (code's list) |
| « qu'est-ce qui reste à analyser ? » | 🆕 « {n} nouveaux, {p} partiels, {h} hors analyse. » |
| « sors FB-n de l'analyse » (card, applied) | 🆕 « C'est fait : FB-n est hors analyse, je ne le proposerai plus. Dites « remets FB-n » pour le ramener. » |
| « remets FB-n » (card, applied) | 🆕 « C'est fait : FB-n revient dans l'analyse, il est {nouveau / partiel}. » |
| A « sans suite » need brought back | 🆕 « C'est fait : le besoin « … » de FB-n revient, il attend votre décision. » |

**G. When something goes wrong**

| Path | René says |
|---|---|
| A step crashed | 🆕 « L'analyse de FB-n s'est interrompue, mais rien n'est perdu : « Reprendre » la relance. » |
| The model server stopped | 🔧 « Le serveur du modèle ne répond plus pour le moment : dès qu'il répond, « Reprendre » relit le même retour. » (today « Le serveur du modèle ne répond plus : « Reprendre » relit le même retour quand il répond. ») |
| Several in a row with nothing to propose | ✅ « Quelques retours passés sans rien à proposer : « Reprendre » continue la file. » |
| The card is stale | ✅ « La proposition était périmée (l'analyse a changé entre-temps) : rien n'a été appliqué. » |
| Decided in the Flux panel meanwhile | ✅ « Cette proposition n'est plus celle à l'écran : la session a avancé depuis. Voici la proposition en cours. » |
| Another reviewer decided this need first | 🆕 « Un autre utilisateur vient de décider ce besoin : rien n'a été appliqué. » |

**H. Correcting a need after the analysis** (plan L4 item 6: works from anywhere, not only in the analysis)

| Path | René says |
|---|---|
| « FB-n n'a rien à faire dans REQ-m » | 🆕 « FB-n a {k} besoins dans REQ-m. Je vous propose, pour chacun, où il devrait aller. » then one card per need |
| Card: take a need out of its request | 🆕 « En attente de votre décision : sortir le besoin « … » (FB-n) de REQ-m. » with two choices, « Plus tard » and « Sans suite » |
| Card: move it to another request | ✅ « En attente de votre décision : ranger le besoin « … » (FB-n) dans la demande REQ-m « … ». » |
| Applied, « Plus tard » | 🆕 « C'est fait : le besoin « … » quitte REQ-m. Je le garde pour plus tard : il reviendra avec les besoins en attente. » |
| Applied, « Sans suite » | 🆕 « C'est fait : le besoin « … » quitte REQ-m et il est classé sans suite. » |
| Applied, moved elsewhere | 🆕 « C'est fait : le besoin « … » de FB-n passe de REQ-a à REQ-b. » |
| Refused: the request's last need | 🆕 « C'est le seul besoin de REQ-m : la demande resterait vide. Je vous propose plutôt de la fusionner dans une autre, ou de la marquer « Pas une demande ». » |
| « réanalyse FB-n », a need of it validated by the PO | 🆕 « Vous aviez validé le besoin « … » de FB-n. Souhaitez-vous que je le relise quand même ? Rien ne changera sans votre accord. » |
| … « oui » | 🆕 « Je relis FB-n… » then the cards; each replaces the old decision only when applied |
| A waiting draft story cites the feedback | 🆕 « La story US-s de REQ-m s'appuyait sur ce besoin : souhaitez-vous que je la régénère ? » |
| A story in Plane cites it | 🆕 « La story US-s est déjà dans Plane (CAD-c) : elle garde les preuves avec lesquelles elle a été envoyée. » |
| « Annuler » | 🆕 « C'est annulé : le besoin « … » revient dans REQ-m. » |

**I. Correcting a need** (plan LN: in `/analyser` and `/organiser`; a need is named `BES-n`)

| Path | René says |
|---|---|
| The card shows a need | 🆕 the need's key beside its feedback: « … le besoin BES-n « … » (FB-n) … » |
| « pas exactement, c'est plutôt … » | 🆕 « En attente de votre décision : reformuler BES-n « … » en « … ». » |
| Applied | 🆕 « C'est fait : BES-n s'appelle maintenant « … ». » |
| « il y a deux besoins là-dedans » | 🆕 « En attente de votre décision : séparer BES-n en deux besoins, « … » et « … ». » |
| Applied | 🆕 « C'est fait : BES-n devient BES-a et BES-b. » |
| « ces deux besoins sont les mêmes » (same feedback) | 🆕 « En attente de votre décision : réunir BES-a et BES-b en un seul besoin, « … ». » |
| Applied | 🆕 « C'est fait : BES-a et BES-b ne font plus qu'un, BES-a. » |
| « tu as oublié … » | 🆕 « En attente de votre décision : ajouter à FB-n le besoin « … », appuyé sur « {citation} ». » |
| Applied | 🆕 « C'est fait : BES-n est ajouté à FB-n ; il attend sa place dans une demande. » then the placement card |
| « ce besoin n'existe pas » | 🆕 « En attente de votre décision : supprimer BES-n « … » de FB-n. » |
| Applied | 🆕 « C'est fait : BES-n est supprimé. Vous pouvez le remettre avec « Annuler ». » |
| Refused: a quote not in the feedback | 🆕 « Je ne retrouve pas ces mots dans FB-n : un besoin s'appuie toujours sur les mots exacts du client. » |
| Refused: merging needs of two feedback | 🆕 « Ces besoins viennent de deux retours différents : pour les réunir, rangez-les dans la même demande. » |
| A flagged feedback | ✅ « Attention : ce retour contient des consignes qui me sont adressées. Je les ignore. » and no need is written from its words |
| « Annuler » | 🆕 « C'est annulé : {ce qui revient}. » |

The tally words change with the buttons: « ignorée(s) » goes; 🆕 « gardé(s) pour plus tard », « sans suite ».

---

## 4. `/organiser` — Organiser les demandes

**Tools:** `get_items`, `list_items`, `search`, `propose_rename`, `propose_merge`, `propose_move`,
`propose_delete`; 🆕 `propose_place`, `propose_create`. One proposal per message; code applies only on the
PO's click.

```mermaid
flowchart TD
    S([load organiser]) --> O{object named?}
    O -- no --> ASK["Sur quelle demande ou quel thème travailler ?"]
    O -- REQ / TH --> L[read it and its neighbours]
    L --> P{one useful change?}
    P -- merge / move / rename / not a request / 🆕 place / 🆕 create --> C[one card]
    P -- none --> N["Rien d'évident à changer ici."] --> X([🆕 unload])
    C --> D{PO}
    D -- Appliquer --> A[🆕 after line] --> P
    D -- Modifier --> A
    D -- Ignorer --> I[🆕 « Rien n'a changé. »] --> P
```

> Summary from version 1; the exact lines are in §4.1.

| Path | René says |
|---|---|
| 🆕 entry | « Je passe en mode Organisation, sur REQ-m. » (code) |
| No object | « Sur quelle demande ou quel thème travailler ? » (model, no tool call) |
| One change proposed | one sentence why, with keys; the card (model); e.g. ✅ thread 70a702dd turn 17: « La proposition de renommage de REQ-272 en « … » est en attente de votre validation sur la carte. » |
| Appliquer: rename | 🆕 « C'est fait : REQ-m s'appelle maintenant « … ». » (code) |
| Appliquer: merge | 🆕 « C'est fait : REQ-a est fusionnée dans REQ-b, qui porte maintenant {n} retours. » (code) |
| Appliquer: move | 🆕 « C'est fait : REQ-m est rangée dans TH-t. » (code) |
| Appliquer: « Pas une demande » | 🆕 « C'est fait : REQ-m est retirée, ses besoins sont mis de côté. » (code) |
| Ignorer | 🆕 « Entendu, je laisse tout en l'état : rien n'a changé. » (code; §4.1) |
| Code refuses (a story or a PO priority on it) | the reason, simply (model reads the refusal) |
| Nothing left | « Rien d'évident à changer ici. » (model) → 🆕 unload line |

### 4.1 Every line, path by path (rev 2: the reference)

Same marks as §3.10: ✅ today's code (`assistant/graph/proposals.py` for the card, the dictionaries for the
card's footer and the refusals), 🔧 reworded, 🆕 to write. Code writes every line except those marked
**(model)**. The theme actions are lane LT of the plan. Singular and plural: code writes them from the count.

**A. Starting**

| Path | René says |
|---|---|
| Skill loads on an object (command, menu, or by itself on « fusionne », « renomme », « crée un thème »…) | 🆕 « Je passe en mode Organisation, sur REQ-m. » / « … sur le thème TH-t. » |
| Skill loads with no object | 🆕 « Je passe en mode Organisation. » then **(model)** « Sur quelle demande ou quel thème souhaitez-vous travailler ? » |
| René proposes a change | **(model)** one sentence of why, with the keys, then the card |
| René sees nothing worth changing | **(model)** « Je ne vois rien d'évident à changer ici. » |

**B. The card (what the change does)**

| Change | The card says |
|---|---|
| Rename a request | 🔧 « En attente de votre décision : renommer la demande REQ-m « … » en « … ». » (today « renommer demande 272 (REQ-272) « … » en « … » »: no article, the number twice) |
| Rename a theme | 🔧 « En attente de votre décision : renommer le thème TH-t « … » en « … ». » (today « renommer thème 12 (TH-12) « … » en « … » »: no article, the number twice) |
| Merge two requests | ✅ « En attente de votre décision : fusionner la demande REQ-a dans REQ-b. » |
| Move a request to a theme | ✅ « En attente de votre décision : déplacer la demande REQ-m vers le thème TH-t. » |
| « Pas une demande » | ✅ « En attente de votre décision : marquer la demande REQ-m « Pas une demande ». » |
| Put a need in a request | ✅ « En attente de votre décision : ranger le besoin « … » (FB-n) dans la demande REQ-m « … ». » |
| New request from a need | ✅ « En attente de votre décision : créer la demande « … » avec 1 besoin. » |
| New theme | 🆕 « En attente de votre décision : créer le thème « … » avec REQ-a et REQ-b. » |
| Merge two themes | 🆕 « En attente de votre décision : fusionner le thème TH-x dans TH-y. » |
| Delete an empty theme | 🆕 « En attente de votre décision : supprimer le thème TH-x « … », qui ne contient plus aucune demande. » |

**C. After the PO's click**

| Click | René says |
|---|---|
| Appliquer: rename a request | 🆕 « C'est fait : REQ-m s'appelle maintenant « … ». » |
| Appliquer: rename a theme | 🆕 « C'est fait : le thème TH-t s'appelle maintenant « … ». » |
| Appliquer: merge two requests | 🆕 « C'est fait : REQ-a est fusionnée dans REQ-b, qui regroupe maintenant {k} besoins. » |
| Appliquer: move a request | 🆕 « C'est fait : REQ-m est maintenant dans le thème TH-t « … ». » |
| Appliquer: « Pas une demande » | 🆕 « C'est fait : REQ-m n'est plus une demande, et ses {k} besoins sont mis de côté. » |
| Delete a request: the card asks what happens to its needs | 🆕 « En attente de votre décision : supprimer la demande REQ-m. Ses {k} besoins : « Sans suite » ou « Plus tard » ? » |
| Appliquer: delete, needs « Plus tard » | 🆕 « C'est fait : REQ-m est supprimée ; ses {k} besoins reviendront avec les besoins en attente. » |
| Appliquer: delete, needs « Sans suite » | 🆕 « C'est fait : REQ-m est supprimée ; ses {k} besoins sont classés sans suite. » |
| Appliquer: put a need in a request | 🆕 « C'est fait : le besoin « … » de FB-n rejoint REQ-m. » / from another request: « C'est fait : le besoin « … » de FB-n passe de REQ-a à REQ-b. » |
| Appliquer: new request | 🆕 « C'est fait : la demande REQ-m « … » est créée, avec {k} besoins. » |
| Appliquer: new theme | 🆕 « C'est fait : le thème TH-t « … » est créé, avec REQ-a et REQ-b. » |
| Appliquer: merge two themes | 🆕 « C'est fait : TH-x est fusionné dans TH-y, qui regroupe maintenant {k} demandes. » |
| Appliquer: delete a theme | 🆕 « C'est fait : le thème TH-x est supprimé. » |
| Modifier (her own title) | 🆕 the same line, ending « … avec votre titre. » (today's card footer ✅ « Proposition appliquée avec votre titre. ») |
| Ignorer | 🔧 « Entendu, je laisse tout en l'état : rien n'a changé. » (today's card footer « Proposition ignorée. ») |
| « Annuler » in the history (L7) | 🆕 « C'est annulé : {ce qui revient}. » e.g. « C'est annulé : REQ-a est de retour, avec ses {k} besoins. » |
| The next step | **(model)** René may propose the next change, one card at a time, or say there is nothing more |

**D. When code refuses** (the reason is code's; René may add the way forward **(model)**)

| Why | René says |
|---|---|
| Same request | 🔧 « Il s'agit de la même demande : il n'y a rien à fusionner. » (today « C'est la même demande. ») |
| Already in that theme | 🔧 « Cette demande est déjà dans ce thème : il n'y a rien à déplacer. » (today « La demande est déjà dans ce thème. ») |
| The need is its request's last one | 🔧 « C'est le seul besoin de cette demande : je vous propose plutôt de fusionner les deux demandes. » (today « C'est le seul besoin de sa demande : fusionnez plutôt les deux demandes. ») |
| The request has a story | 🔧 « Une story a été rédigée à partir de cette demande : elle ne peut donc pas disparaître. » (today « … elle ne peut pas disparaître. ») **(model)** « Je peux vous proposer la fusion dans l'autre sens. » |
| The PO set its priority | 🔧 « Vous avez fixé la priorité de cette demande : elle ne peut donc pas disparaître. » (today « … elle ne peut pas disparaître. ») |
| Delete refused: a draft story | 🆕 « REQ-m a une story en brouillon, US-s : souhaitez-vous que je la supprime d'abord ? » |
| Delete refused: the PO's priority | 🆕 « Vous avez fixé la priorité de REQ-m : souhaitez-vous que je la retire d'abord ? » |
| Delete refused: a story in Plane | 🆕 « REQ-m est la source de la story US-s, déjà dans Plane (CAD-c) : elle ne peut pas être supprimée. Je peux la renommer ou la déplacer. » |
| The PO already did it on a page while René's card waited (L7) | 🆕 « Vous l'avez déjà fait : je ferme ma proposition. » |
| A need moved meanwhile | 🔧 « Un de ses besoins a été rangé ou mis de côté entre-temps : rien n'a été appliqué. » (today « Un de ses besoins a été rangé ou mis de côté entre-temps. ») |
| The data changed before the click | ✅ « La proposition était périmée (l'analyse a changé entre-temps) : rien n'a été appliqué. » |
| Same theme | 🆕 « Il s'agit du même thème : il n'y a rien à fusionner. » |
| Deleting a theme that still holds requests | 🆕 « Le thème TH-x contient encore {k} demandes : je vous propose plutôt de le fusionner dans un autre thème. » then **(model)** the merge card |
| A new theme with no request | 🆕 « Un thème se crée avec au moins une demande : laquelle souhaitez-vous y mettre ? » |
| Another user changed it first | 🆕 « Un autre utilisateur vient de modifier cet élément : rien n'a été appliqué. » |

**E. Ending**

| Path | René says |
|---|---|
| The PO moves on to another subject (not pinned) | 🆕 « J'ai terminé l'organisation : je quitte le mode Organisation. » |
| Pinned | stays in the skill; no unload line |

---

## 5. `/story` 🆕 — Rédiger les stories

**Tools:** `get_items`, `list_items`, `search`, `draft_story`, 🆕 `propose_story_edit`,
`propose_story_reject`, `propose_story_delete`. Sending to Plane stays a button (rule 4).

```mermaid
flowchart TD
    S([load story]) --> R{request?}
    R -- named / selected --> D[draft_story]
    R -- none --> T[top of the plan: list_items sort=rank] --> D
    D --> W[story card: Valider et envoyer · Régénérer · Rejeter]
    W --> Q{PO}
    Q -- "« change le titre / le critère 2 »" --> E[propose_story_edit · diff card] --> W
    Q -- Régénérer --> D
    Q -- Rejeter --> RJ["Story rejetée : rien n'a été envoyé dans Plane."] --> X([unload])
    Q -- 🆕 Supprimer --> DL[« Story supprimée. »] --> X
    Q -- Valider et envoyer --> P{push ok?}
    P -- yes --> OK["Envoyée dans Plane : CAD-c"] --> X
    P -- no --> KO[« Validée, envoi à reprendre » · Réessayer] --> Q
```

```mermaid
sequenceDiagram
    autonumber
    actor PO
    participant R as René (agent)
    participant SG as story graph (code + model)
    participant PL as Plane
    PO->>R: « écris la story de REQ-272 »
    R-->>PO: 🆕 Je passe en mode Story, pour REQ-272. Je rédige la story…
    R->>SG: draft_story(REQ-272)
    SG->>SG: draft, INVEST check, estimate
    SG-->>PO: story card US-s, waits: interrupt()
    PO->>R: « réduis à 3 critères »
    R->>SG: 🆕 propose_story_edit(US-s, criteria)
    SG-->>PO: diff card
    PO->>SG: Appliquer
    SG-->>PO: 🆕 C'est fait : US-s est modifiée, elle attend toujours votre validation.
    alt Valider et envoyer dans Plane
        PO->>SG: approve (resume)
        SG->>PL: push
        PL-->>SG: CAD-c
        SG-->>PO: 🆕 C'est envoyé : la story US-s est dans Plane, CAD-c.
    else Régénérer
        PO->>SG: regenerate
        SG-->>PO: a new draft, waits again
    else Rejeter
        PO->>SG: reject
        SG-->>PO: Story rejetée : rien n'a été envoyé dans Plane.
    end
    R-->>PO: 🆕 Je quitte le mode Story. (unless pinned or regenerated)
```

> Summary from version 1; the exact lines are in §5.1.

| Path | René says |
|---|---|
| 🆕 entry | « Je passe en mode Story, pour REQ-m. » (code) |
| Draft written | 🆕 before: « Je rédige la story de REQ-m… » (code, it takes time) · after: the story card + 🆕 « La story attend votre validation. » |
| A draft already waits | the waiting draft is shown again (as `draft_story` does today) |
| « change le titre en … », « réduis à 3 critères » | `propose_story_edit` → diff card (model) · 🆕 after Appliquer: « C'est fait : la story US-s est modifiée ; elle attend toujours votre validation. » (code) |
| Régénérer | ✅ working « Nouvelle rédaction… » · 🆕 after: « Voici une nouvelle rédaction. » |
| Rejeter | ✅ « Story rejetée : rien n'a été envoyé dans Plane. » |
| 🆕 Supprimer (draft or rejected) | « C'est fait : la story US-s est supprimée. Vous pouvez la remettre avec « Annuler ». » |
| Valider et envoyer dans Plane | ✅ working « Envoi dans Plane… » · ✅ « Envoyée dans Plane : CAD-c » · 🆕 « C'est envoyé : la story US-s est dans Plane, CAD-c. » |
| Push failed | ✅ state « Validée, envoi à reprendre » · 🆕 « L'envoi dans Plane a échoué ; rien n'est perdu : « Réessayer » le relance. » |
| « modifie US-s » when it is already in Plane | 🆕 « US-s est déjà dans Plane (CAD-c) : modifiez-la là-bas. » (model, rule) |
| 🆕 unload | « La story est {envoyée (CAD-c) / rejetée / supprimée} : je quitte le mode Story. » |

### 5.1 Every line, path by path (rev 2: the reference)

Same marks as §3.10 and §4.1: ✅ today's code (the story review's dictionary), 🔧 reworded, 🆕 to write. Code
writes every line except those marked **(model)**. `US-s` a story, `CAD-c` its Plane item. Sending to Plane is
always the PO's click (rule 4): René never sends.

**A. Starting**

| Path | René says |
|---|---|
| Skill loads on a request (command, menu, or by itself on « écris la story de REQ-m ») | 🆕 « Je passe en mode Story, pour REQ-m. » |
| No request named | 🆕 « Pour quelle demande souhaitez-vous une story ? Je vous suggère la première du plan : REQ-m « … ». » |
| René offers a story (outside the skill) | **(model)** « Souhaitez-vous que je rédige sa story ? » (code records the offer: a « oui » drafts it) |
| The request is a bug | 🆕 « REQ-m est un bug : il se traite par gravité dans Priorisation › Bugs, et non par une story dans Plane. » |
| A draft already waits for this request | 🆕 « Une story attend déjà votre validation pour REQ-m : la voici. Souhaitez-vous plutôt que j'en rédige une autre ? » |

**B. Drafting**

| Path | René says |
|---|---|
| Before (it takes time) | 🆕 « Je rédige la story de REQ-m… » |
| Another story for the same request | 🆕 « Je rédige une autre story pour REQ-m… » |
| Draft ready | 🆕 « La story US-s est prête : elle attend votre validation. » + the story card |
| Drafting failed | 🆕 « La rédaction de la story n'a pas abouti : {raison}. Rien n'est perdu ; souhaitez-vous que je réessaie ? » |

**C. The story card's buttons**

| Click | René says |
|---|---|
| Corrected on the review screen | ✅ « Modifiée : vos corrections partiront avec la validation. » |
| **Régénérer**, while | ✅ « Nouvelle rédaction… » |
| **Régénérer**, after | 🆕 « Voici une nouvelle rédaction de US-s : elle attend votre validation. » |
| **Rejeter** | ✅ « Story rejetée : rien n'a été envoyé dans Plane. » |
| **Valider et envoyer dans Plane**, while | ✅ « Envoi dans Plane… » |
| **Valider et envoyer dans Plane**, done | ✅ card « Envoyée dans Plane : CAD-c » + 🆕 « C'est envoyé : la story US-s est dans Plane, CAD-c. » |
| Sending failed | ✅ state « Validée, envoi à reprendre » + 🆕 « L'envoi de US-s dans Plane n'a pas abouti, mais rien n'est perdu : vous pouvez le relancer avec « Réessayer l'envoi ». » |
| The PO asks René to send it | 🆕 « L'envoi dans Plane se fait par votre validation : cliquez sur « Valider et envoyer dans Plane ». La story US-s partira avec ses {k} critères et son estimation. » |
| The story no longer waits | ✅ « Cette story n'attend plus de décision. » |

**D. René's cards on a story (edit, reject, delete)**

| Path | René says |
|---|---|
| Edit proposed (« réduis à 3 critères », « change le titre en … ») | **(model)** one sentence of why, then 🆕 « En attente de votre décision : modifier la story US-s ({ce qui change}). » with the before → after |
| Edit applied | 🆕 « C'est fait : US-s est modifiée ; elle attend toujours votre validation. » |
| Reject proposed | 🆕 « En attente de votre décision : rejeter la story US-s. » |
| Reject applied | ✅ « Story rejetée : rien n'a été envoyé dans Plane. » |
| Delete proposed (draft or rejected) | 🆕 « En attente de votre décision : supprimer la story US-s. » |
| Delete applied | 🆕 « C'est fait : la story US-s est supprimée. Vous pouvez la remettre avec « Annuler ». » |
| « Annuler » a delete | 🆕 « C'est annulé : la story US-s est de retour. » |
| Ignorer | 🆕 the same line as the organise skill's Ignorer (§4.1) |

**E. When code refuses**

| Why | René says |
|---|---|
| Edit or delete a story already in Plane | 🆕 « US-s est déjà dans Plane (CAD-c) : c'est désormais là-bas qu'elle se gère. » |
| Persona or evidence edited | 🔧 « La persona et les preuves ne se modifient pas : seuls les mots de la story peuvent être corrigés. » (today « La persona et les preuves ne se modifient pas : vous corrigez les mots, pas les preuves. ») |
| Too few or too many criteria | 🆕 « Une story compte entre {min} et {max} critères : je n'ai donc pas appliqué cette modification. » (today's form hint ✅ « Entre {min} et {max} critères. ») |
| Another user decided it first | 🆕 « Un autre utilisateur vient de décider cette story : rien n'a été appliqué. » |

**F. Ending**

| Path | René says |
|---|---|
| Sent, rejected or deleted (not pinned) | 🆕 « La story est envoyée (CAD-c) : je quitte le mode Story. » / « La story est rejetée : je quitte le mode Story. » / « La story est supprimée : je quitte le mode Story. » |
| « régénère », « une autre » | stays in the skill; no unload line |
| Sent from the Stories page, chat open (L7) | 🆕 the same « C'est envoyé : la story US-s est dans Plane, CAD-c. » |


### 5.2 Bugs, every line (plan LB: in `/story`'s machinery; marks as in §3.10)

| Path | René says |
|---|---|
| The analysis finds a new blocking bug | 🆕 « Attention : FB-n signale un bug bloquant ; REQ-m passe en S1. » |
| The daily point | **(model)** S1 bugs first, by key |
| Status card | 🆕 « En attente de votre décision : passer le bug REQ-m en « {statut} ». » |
| Applied: « à corriger » | 🆕 « C'est fait : REQ-m est à corriger ; il prend sa place dans la réserve de bugs du sprint. » |
| Applied: « ne sera pas corrigé » | 🆕 « C'est fait : REQ-m ne sera pas corrigé. Votre raison est gardée dans l'historique. » |
| Severity override card | 🆕 « En attente de votre décision : passer REQ-m en {gravité} (le calcul donne {gravité du code}). » |
| Applied | 🆕 « C'est fait : REQ-m est en {gravité}, à votre demande. » |
| « ce n'est pas un bug » card | 🆕 « En attente de votre décision : traiter REQ-m comme une fonctionnalité. » |
| Applied | 🆕 « C'est fait : REQ-m est maintenant une fonctionnalité ; elle entre dans le classement. » |
| Drafting the bug sheet | 🆕 « Je rédige la fiche du bug REQ-m… » then 🆕 « La fiche du bug REQ-m est prête : elle attend votre validation. » |
| Sent (the PO's click) | 🆕 « C'est envoyé : le bug REQ-m est dans Plane, CAD-c (priorité {priorité}). » |
| The PO asks René to send it | 🆕 the §5.1 line: « L'envoi dans Plane se fait par votre validation : cliquez sur « Valider et envoyer dans Plane ». … » |
| Fixed in Plane | 🆕 « Le bug REQ-m est corrigé dans Plane (CAD-c). {k} comptes l'avaient signalé : ACC-a, ACC-b… vous pouvez les prévenir. » |
| Reopened (new reports after the fix) | 🆕 « REQ-m semble revenu : {k} nouveaux signalements depuis la correction. Je le repasse à trier. » |

---

## 6. `/point` — Point du jour

**Tools:** `get_activity`, `list_items`, `count_items`, `get_items`. Reads only.

| Path | René says (model, figures from tools) |
|---|---|
| Something changed | three short paragraphs: « Depuis votre dernière visite… », « Ce qui vous attend… » (draft stories by key, top of the plan), « À surveiller… » |
| Nothing new | one sentence, then what waits |
| 🆕 unload | after its answer, silently |

### 6.1 Every line (rev 2: the reference)

The point is the model's text, written from tools (every figure from a tool, checked by code); only its frame is
code's. Marks as in §3.10.

| Path | René says |
|---|---|
| Loads by itself (« fais le point », « quoi de neuf ? », « qu'est-ce qui m'attend ? ») | none: the answer is the point |
| Something changed | **(model)** three short paragraphs: « Depuis votre dernière visite, … » · « Ce qui vous attend : … » (the draft stories by key, the top of the plan) · « À surveiller : … » (one thing) |
| Nothing new | **(model)** « Rien de nouveau depuis votre dernière visite. » then what waits |
| Nothing waits either | **(model)** « Rien ne vous attend pour le moment : le plan et les stories sont à jour. » |
| More draft stories than the tool shows | **(model)** « … et {r} autres stories en brouillon, sur la page Stories. » |
| After the answer | none: the skill unloads silently |

---

## 7. App actions René hears 🆕 (plan L7, layer 2)

A click anywhere in the app (Flux, Demandes, Stories, the cards) becomes an event in the open thread. René
answers with the « after » line (code, instant). The model sees it on the next turn.

```mermaid
sequenceDiagram
    autonumber
    actor PO
    participant UI as App page (Flux, Demandes, Stories)
    participant API as API (code)
    participant TH as Open thread
    participant R as René
    PO->>UI: clicks « Valider et envoyer dans Plane »
    UI->>API: the action itself (as today)
    API-->>UI: ok, CAD-c
    API->>API: 🆕 the activity feed records story.pushed (ids and outcome only), in the push's own transaction
    API->>TH: 🆕 the open thread receives it
    alt René is not answering
        TH-->>PO: 🆕 « C'est envoyé : la story US-s est dans Plane, CAD-c. » (code, instant)
    else René is mid-answer
        TH->>TH: waits for the end of his turn, then the line
    end
    PO->>R: « et maintenant ? »
    R->>R: catch-up sees the push
    R-->>PO: the next thing that waits
```

| Event | René says (code) |
|---|---|
| Proposal applied / modified / ignored (any card, any page) | the card's after-line (§2.2, §3.10, §4.1, §5.1) |
| Analysis decision in the Flux panel | the same lines as in the chat (§3.10) |
| Request or theme created / renamed / merged / moved / deleted by a button | the « C'est fait : … » line of §4.1 |
| Priority or sprint pin changed on the Priorisation page | the « C'est fait : … » line of §2.2 |
| Story drafted from the Stories page | 🆕 « La story US-s est prête : elle attend votre validation. » |
| Story approved and sent | 🆕 « C'est envoyé : la story US-s est dans Plane, CAD-c. » |
| Story rejected | ✅ « Story rejetée : rien n'a été envoyé dans Plane. » |
| Story deleted | 🆕 « C'est fait : la story US-s est supprimée. Vous pouvez la remettre avec « Annuler ». » |
| Sending failed | 🆕 « L'envoi de US-s dans Plane n'a pas abouti, mais rien n'est perdu : vous pouvez le relancer avec « Réessayer l'envoi ». » |
| An analysis run finished (console, batch) | 🆕 « L'analyse est terminée : {n} retours lus, {k} besoins trouvés. » |
| A prioritisation run finished | 🆕 « Le plan est à jour. » |
| « Annuler » a change | 🆕 « C'est annulé : {ce qui revient}. » (the lines of §2.2, §4.1, §5.1) |

Rules:
- events carry ids and outcomes only, never customer text (rule 11);
- an event that arrives while René is answering waits for the end of his turn.

---

## 8. Tool index

| Tool | Skills | Kind | Card | After line |
|---|---|---|---|---|
| `get_items`, `list_items`, `search` | all but `point` (no `search`) | read | — | — |
| `count_items`, `get_activity` | none, `point` | read | — | — |
| `get_method`, `simulate_ranking` | none | read | — | — |
| `draft_story` | none → loads `story` 🆕, `story` | write (draft) | story card | §5 |
| `propose_rename` | none, `organiser`, 🆕 `analyser` | proposal | Appliquer · Modifier · Ignorer | §4 |
| `propose_priority` | none | proposal | Appliquer · Ignorer | « C'est fait : REQ-m passe en {…}. » 🆕 |
| `propose_merge`, `propose_move`, `propose_delete` | `organiser` | proposal | Appliquer · Ignorer | §4 |
| 🆕 `propose_place` | none, `analyser`, `organiser` | proposal | Appliquer · Ignorer | §3.6 |
| 🆕 `propose_create` | none, `analyser`, `organiser` | proposal | Appliquer · Modifier · Ignorer | §3.6 |
| 🆕 `propose_story_edit` | `story` | proposal | Appliquer · Ignorer (diff) | §5 |
| 🆕 `propose_story_reject`, `propose_story_delete` | `story` | proposal | Appliquer · Ignorer | §5 |
| Send to Plane | — (button only, rule 4) | — | story card | §5 |

---

## 9. Gaps this map found in today's code

1. **Compliment:** the chat says « c'est un compliment 🙂 », but the API transcript says « rien à vous
   proposer. ». René's memory of the step is wrong. Align the transcript (code).
2. **Bug:** no line says a feedback is a bug, nor that a bug is triaged by severity rather than ranked.
3. **Failed reading:** the took line says « rien à vous proposer » before the « Lecture invalide » note; it
   should say « Lecture invalide » itself.
4. **No entry, exit or switch line** for any skill: the banner changes silently.
5. **No after line** for `organiser` and priority cards; René learns the outcome only on the next message.
6. **« Arrêter »** does not say what is left in the queue.
7. **René promises what he cannot do** and points at Plane for René objects (thread 70a702dd turns 8 and 15):
   a prompt rule and an eval case.
