// Words of the product film, the landing's film (./product-scenes.ts), English (the reference) and French. The
// surfaces speak the real product's words: the web app's menu, screens and buttons are those of web/lib/i18n/en.ts
// and fr.ts (the six screens of the menu, « Valider et envoyer dans Plane », « À valider », « Envoyée dans Plane :
// CAD-58 », « Demander à René », the Impact levels and the « taille »); the developer console is English in both
// languages (ADR-025), as in the product, so its words (graph and node names) live in ./product-scenes.ts. The words
// shared with the system film (the rising theme, the story's label, the chat question, « ids checked ») come from
// ./text.ts, so the two films say them the same way.

import type { Lang } from './text';

/** The stack's bricks, as ./product-scenes.ts draws them. */
export type BrickId = 'server' | 'graphs' | 'postgres' | 'silo' | 'mailpit' | 'plane';

export interface ProductWords {
	figure: string; // the drawing's description (the svg's <desc>)
	stage: string; // its accessible name (the svg's <title>)
	caption: string; // the figure's caption, read by assistive tech (the landing shows no text under the film)
	stillNote: string; // shown under the still frame (reduced motion)
	watch: string; // phones: the button that opens the film in a full-viewport dialog
	enlarge: string; // the same button under reduced motion, where the dialog shows the still, larger
	close: string; // the dialog's close button (its accessible name)
	rotate: string; // in the dialog, on a phone held upright
	transcript: string[]; // the film, moment by moment (only if a page asks for the transcript)
	bricks: Record<BrickId, [string, string[]]>; // each brick: its name, then its sub-lines (a short « or any… »)
	surfaces: [string, string, string]; // over each frame on the right: the web app, the console, Plane
	nav: [string, string, string, string, string, string]; // the web app's menu, in its order (web: _lib/screens.ts)
	rising: string; // beside the rising theme (the web app's « En hausse »)
	requests: string[]; // the three ranked requests (written by René)
	judged: string[]; // René's judgement of each: its Impact level and its size (written by René)
	decimal: '.' | ','; // code's numbers, as the web app writes them
	toReview: string; // the story's status while it waits for the PO
	given: string; // the acceptance criteria's keywords
	approve: string; // the story's button
	pushed: (ref: string) => string; // the web app once the story is in Plane
	ask: string; // the chat window's title
	legend: [string, string, string]; // who did it: René writes, code computes, you decide
	beats: [string, string, string, string, string, string]; // the in-scene captions, one per moment (8 words at most)
}

const en: ProductWords = {
	figure:
		'René in one picture. In the middle, René’s chip stands on the LLM server (self-hosted, or the Mistral API behind pseudonymisation), above LangGraph, which runs René’s graphs; beside them Postgres with pgvector and silo, the S3 storage. On the left, Mailpit (or any e-mail provider) and Plane (or any backlog tool with an intake), where customer feedback comes from. On the right, the three surfaces where the work shows up: the developer console, where each graph’s run ticks node by node; the Product Owner’s web app, with its feedback, themes, plan and stories; and Plane’s backlog, where an approved story lands. René reads and writes in violet, code computes in grey, the Product Owner decides in white, and the feedback ids travel with the work.',
	stage: 'Animated picture of René, the Product Owners’ copilot: its stack, its graphs at work, the web app, the console and Plane',
	caption:
		'Feedback leaves Mailpit, Plane and storage and is kept once, with its id, in Postgres. René reads it, grounds it in the documentation and writes the requests; code groups them into themes and René names them. René judges Impact and size, code computes RICE and the plan. René drafts the user story and the graph stops: only the Product Owner’s approval in the web app sends it to Plane, with its evidence. Asked in the chat, René answers citing the feedback ids, which code checks. Meanwhile the console shows each graph’s run, node by node.',
	stillNote: 'Reduced motion: the whole system in one still frame.',
	watch: 'Watch the animation',
	enlarge: 'View full screen',
	close: 'Close',
	rotate: 'Turn your phone sideways for a larger view.',
	transcript: [
		'René’s chip stands on its stack: the LLM server (self-hosted, Gemma 4 on a Mac mini today, or the Mistral API behind pseudonymisation), LangGraph for its graphs, Postgres with pgvector, and silo for S3 storage. Mailpit and Plane are the outside systems it reads and writes.',
		'The ingest graph fetches an e-mail from Mailpit, an Intake ticket and a comment from Plane, and an in-app message from storage; a repeat is dropped, each message is saved once in Postgres with its id, and the raw payloads are archived in silo. The web app’s Flux lists them.',
		'The analyze graph runs its four stages: read_new_feedback (René reads each message), ground_needs (René judges each need against the documentation), plan_requests (René writes the requests and matches them to Plane’s backlog) and group_themes (code groups, René names). The Analysis screen shows the rising theme with its ids.',
		'The prioritize graph: René assesses Impact and size; code scores RICE and places the plan by MoSCoW. The Prioritization screen shows it.',
		'The stories graph: René drafts the story, an INVEST critic checks it, René estimates it, and the graph stops at review (interrupt()). The Product Owner clicks “Approve and send to Plane”; only then is the story pushed to Plane, with its feedback ids, and exported to storage.',
		'In the web app’s chat the Product Owner asks “Which themes are rising?”; the assistant graph’s tool reads Postgres and René answers citing the ids, which code checks.',
	],
	bricks: {
		server: ['LLM server', ['self-hosted · Gemma 4', 'or the Mistral API']],
		graphs: ['LangGraph', ['René’s graphs']],
		postgres: ['Postgres', ['+ pgvector']],
		silo: ['silo', ['S3 storage']],
		mailpit: ['Mailpit', ['or any SMTP /', 'e-mail provider']],
		plane: ['Plane', ['or Jira, Asana…:', 'any backlog tool', 'with an intake']],
	},
	surfaces: ['the PO’s web app', 'developer console', 'the backlog'],
	nav: ['Dashboard', 'Flux', 'Analysis', 'Requests', 'Prioritization', 'Stories'],
	rising: 'Rising',
	requests: ['Gantt PDF export', 'Webhooks', 'Custom fields'],
	judged: ['Impact High · size M', 'Impact Medium · size S', 'Impact Low · size L'],
	decimal: '.',
	toReview: 'To review',
	given: 'Given · When · Then',
	approve: 'Approve and send to Plane',
	pushed: (ref) => `Sent to Plane: ${ref}`,
	ask: 'Ask René',
	legend: ['written by René', 'computed by code', 'decided by you'],
	beats: [
		'Every channel in, each message kept once',
		'René reads, grounds and names; code groups',
		'René judges; code computes the plan',
		'René drafts the story, with its evidence',
		'Nothing reaches Plane without your approval',
		'Ask René: every answer cites its evidence',
	],
};

const fr: ProductWords = {
	figure:
		'René en une image. Au centre, la puce de René est posée sur le serveur LLM (auto-hébergé, ou l’API Mistral derrière une pseudonymisation), au-dessus de LangGraph, qui exécute ses graphes ; à côté, Postgres avec pgvector et silo, le stockage S3. À gauche, Mailpit (ou tout fournisseur e-mail) et Plane (ou tout outil de backlog avec une intake), d’où viennent les retours clients. À droite, les trois surfaces où le travail apparaît : la console développeur, où l’exécution de chaque graphe avance nœud par nœud ; l’application web du Product Owner, avec ses retours, ses thèmes, son plan et ses stories ; et le backlog de Plane, où arrive une story validée. René lit et écrit en violet, le code calcule en gris, le Product Owner décide en blanc, et les ids des retours suivent le travail.',
	stage: 'Image animée de René, le copilote des Product Owners : sa stack, ses graphes à l’œuvre, l’application web, la console et Plane',
	caption:
		'Les retours partent de Mailpit, de Plane et du stockage et sont gardés une fois, avec leur id, dans Postgres. René les lit, les confronte à la documentation et rédige les demandes ; le code les regroupe en thèmes et René les nomme. René juge l’Impact et la taille, le code calcule RICE et le plan. René rédige la user story et le graphe s’arrête : seule la validation du Product Owner dans l’application web l’envoie dans Plane, avec ses preuves. Interrogé dans la conversation, René répond en citant les ids des retours, que le code vérifie. Pendant ce temps, la console montre l’exécution de chaque graphe, nœud par nœud.',
	stillNote: 'Animations réduites : tout le système en une image fixe.',
	watch: 'Voir l’animation',
	enlarge: 'Voir en plein écran',
	close: 'Fermer',
	rotate: 'Tournez votre téléphone pour l’agrandir.',
	transcript: [
		'La puce de René est posée sur sa stack : le serveur LLM (auto-hébergé, Gemma 4 sur un Mac mini aujourd’hui, ou l’API Mistral derrière une pseudonymisation), LangGraph pour ses graphes, Postgres avec pgvector, et silo pour le stockage S3. Mailpit et Plane sont les systèmes extérieurs qu’il lit et écrit.',
		'Le graphe ingest récupère un e-mail dans Mailpit, un ticket Intake et un commentaire dans Plane, et un message in-app dans le stockage ; un doublon est écarté, chaque message est enregistré une fois dans Postgres avec son id, et les contenus bruts sont archivés dans silo. Le Flux de l’application les liste.',
		'Le graphe analyze enchaîne ses quatre étapes : read_new_feedback (René lit chaque message), ground_needs (René confronte chaque besoin à la documentation), plan_requests (René rédige les demandes et les rapproche du backlog Plane) et group_themes (le code regroupe, René nomme). L’écran Analyse montre le thème en hausse, avec ses ids.',
		'Le graphe prioritize : René évalue l’Impact et la taille ; le code calcule RICE et place le plan par MoSCoW. L’écran Priorisation le montre.',
		'Le graphe stories : René rédige la story, un critique INVEST la vérifie, René l’estime, et le graphe s’arrête à review (interrupt()). Le Product Owner clique « Valider et envoyer dans Plane » ; alors seulement la story est envoyée dans Plane, avec les ids de ses retours, et exportée dans le stockage.',
		'Dans la conversation de l’application, le Product Owner demande « Quels thèmes montent ? » ; l’outil du graphe assistant lit Postgres et René répond en citant les ids, vérifiés par le code.',
	],
	bricks: {
		server: ['Serveur LLM', ['auto-hébergé · Gemma 4', 'ou l’API Mistral']],
		graphs: ['LangGraph', ['les graphes de René']],
		postgres: ['Postgres', ['+ pgvector']],
		silo: ['silo', ['stockage S3']],
		mailpit: ['Mailpit', ['ou tout fournisseur', 'SMTP / e-mail']],
		plane: ['Plane', ['ou Jira, Asana… :', 'tout outil de backlog', 'avec une intake']],
	},
	surfaces: ['l’application du PO', 'console développeur', 'le backlog'],
	nav: ['Tableau de bord', 'Flux', 'Analyse', 'Demandes', 'Priorisation', 'Stories'],
	rising: 'En hausse',
	requests: ['Export PDF du Gantt', 'Webhooks', 'Champs perso.'],
	judged: ['Impact Fort · taille M', 'Impact Moyen · taille S', 'Impact Faible · taille L'],
	decimal: ',',
	toReview: 'À valider',
	given: 'Étant donné · Quand · Alors',
	approve: 'Valider et envoyer dans Plane',
	pushed: (ref) => `Envoyée dans Plane : ${ref}`,
	ask: 'Demander à René',
	legend: ['écrit par René', 'calculé par le code', 'décidé par vous'],
	beats: [
		'Tous les canaux, chaque message gardé une fois',
		'René lit, ancre et nomme ; le code regroupe',
		'René juge ; le code calcule le plan',
		'René rédige la story, preuves à l’appui',
		'Rien n’arrive dans Plane sans votre validation',
		'Demandez à René : chaque réponse cite ses preuves',
	],
};

export const PRODUCT_WORDS: Record<Lang, ProductWords> = { en, fr };
