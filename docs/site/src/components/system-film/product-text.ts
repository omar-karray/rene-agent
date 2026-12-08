// Words of the product film, the landing's film (./product-scenes.ts), English (the reference) and French. The
// surfaces speak the real product's words: the web app's screens and buttons are those of web/lib/i18n/en.ts and
// fr.ts (« Flux », « Analyse », « Priorisation », « Stories », « Valider et envoyer dans Plane », « Demander à
// René »); the developer console is English in both languages (ADR-025), as in the product, so its words live in
// ./product-scenes.ts. The words shared with the system film (the rising theme, the story's label, the chat
// question, « ids checked ») come from ./text.ts, so the two films say them the same way.

import type { Lang } from './text';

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
	selfHosted: string; // under « René », the chip: what it is
	stack: [string, string][]; // the stack under René, top to bottom: name, sub-line
	feedback: string; // over the channels
	channels: string[]; // the four channels, on the left
	surfaces: [string, string, string]; // over each frame on the right: the web app, the console, Plane
	nav: [string, string, string, string]; // the web app's screens, as its menu names them
	rising: string; // beside the rising theme (the web app's « Analyse »)
	requests: string[]; // the three ranked requests (written by René)
	judged: string[]; // René's judgement of each: impact and effort (written by René)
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
		'René in one picture: in the middle, René, a language model you host, standing on the stack it is built with (its graphs, the LLM server, Postgres with pgvector, storage). On the left, customer feedback arrives from four channels. On the right, the three surfaces where its work shows up: the developer console, where each run ticks step by step; the Product Owner’s web app, where the themes, the ranking and the stories appear; and Plane, where an approved story lands. René reads and writes in violet, code computes in grey, the Product Owner decides in white, and the feedback ids travel with the work.',
	stage: 'Animated picture of René, the Product Owners’ copilot: the feedback comes in, the web app, the console and Plane show the work',
	caption:
		'Feedback arrives from every channel and is kept once, with its id. René reads it and names the themes, code groups them; René judges impact and effort, code computes the ranking. René drafts the user story and waits: only the Product Owner’s approval in the web app sends it to Plane, with its evidence. Asked in the chat, René answers citing the feedback ids, which code checks. Meanwhile the console shows each run, step by step.',
	stillNote: 'Reduced motion: the whole system in one still frame.',
	watch: 'Watch the animation',
	enlarge: 'View full screen',
	close: 'Close',
	rotate: 'Turn your phone sideways for a larger view.',
	transcript: [
		'René, the model chip, stands on its stack: its graphs (LangGraph), the LLM server you host, Postgres with pgvector, S3 storage.',
		'E-mails, Intake tickets, comments and in-app messages flow into René; a repeat is dropped, each message is kept once with its id. The console shows the ingest run; the web app’s Flux lists the messages.',
		'René reads each message; code groups the alike into themes and René names them. The web app’s Analysis shows the rising theme with its ids.',
		'René judges impact and effort; code computes RICE and the rank. The web app’s Prioritization shows the ranking.',
		'René drafts the user story with its evidence and stops (interrupt()). The Product Owner clicks “Approve and send to Plane”; only then does the story reach Plane, with its feedback ids.',
		'In the web app’s chat the Product Owner asks “Which themes are rising?”; a tool reads René’s data and René answers citing the ids, which code checks.',
	],
	selfHosted: 'self-hosted LLM',
	stack: [
		['Graphs', 'LangGraph'],
		['LLM server', 'yours'],
		['Postgres', 'pgvector'],
		['Storage', 'S3'],
	],
	feedback: 'customer feedback',
	channels: ['E-mails', 'Intake', 'Comments', 'In-app'],
	surfaces: ['the PO’s web app', 'developer console', 'the backlog'],
	nav: ['Flux', 'Analysis', 'Prioritization', 'Stories'],
	rising: 'rising',
	requests: ['Gantt PDF export', 'Webhooks', 'Custom fields'],
	judged: ['impact high · effort M', 'impact medium · effort S', 'impact low · effort L'],
	toReview: 'to review',
	given: 'Given · When · Then',
	approve: 'Approve and send to Plane',
	pushed: (ref) => `Sent to Plane: ${ref}`,
	ask: 'Ask René',
	legend: ['written by René', 'computed by code', 'decided by you'],
	beats: [
		'Every channel, one inbox: each message kept once',
		'René reads and names; code groups',
		'René judges; code computes the ranking',
		'René drafts the story, with its evidence',
		'Nothing reaches Plane without your approval',
		'Ask René: every answer cites its evidence',
	],
};

const fr: ProductWords = {
	figure:
		'René en une image : au centre, René, un modèle de langage que vous hébergez, posé sur la stack qui le construit (ses graphes, le serveur LLM, Postgres avec pgvector, le stockage). À gauche, les retours clients arrivent de quatre canaux. À droite, les trois surfaces où son travail apparaît : la console développeur, où chaque exécution avance étape par étape ; l’application web du Product Owner, où paraissent les thèmes, le classement et les stories ; et Plane, où arrive une story validée. René lit et écrit en violet, le code calcule en gris, le Product Owner décide en blanc, et les ids des retours suivent le travail.',
	stage: 'Image animée de René, le copilote des Product Owners : les retours arrivent, l’application web, la console et Plane montrent le travail',
	caption:
		'Les retours arrivent de tous les canaux et sont gardés une fois, avec leur id. René les lit et nomme les thèmes, le code les regroupe ; René juge l’impact et l’effort, le code calcule le classement. René rédige la user story et attend : seule la validation du Product Owner dans l’application web l’envoie dans Plane, avec ses preuves. Interrogé dans la conversation, René répond en citant les ids des retours, que le code vérifie. Pendant ce temps, la console montre chaque exécution, étape par étape.',
	stillNote: 'Animations réduites : tout le système en une image fixe.',
	watch: 'Voir l’animation',
	enlarge: 'Voir en plein écran',
	close: 'Fermer',
	rotate: 'Tournez votre téléphone pour l’agrandir.',
	transcript: [
		'René, la puce du modèle, est posé sur sa stack : ses graphes (LangGraph), le serveur LLM que vous hébergez, Postgres avec pgvector, un stockage S3.',
		'E-mails, tickets Intake, commentaires et messages in-app arrivent dans René ; un doublon est écarté, chaque message est gardé une fois avec son id. La console montre l’exécution d’ingest ; le Flux de l’application liste les messages.',
		'René lit chaque message ; le code regroupe les retours semblables en thèmes et René les nomme. L’écran Analyse montre le thème qui monte, avec ses ids.',
		'René juge l’impact et l’effort ; le code calcule RICE et le rang. L’écran Priorisation montre le classement.',
		'René rédige la user story avec ses preuves et s’arrête (interrupt()). Le Product Owner clique « Valider et envoyer dans Plane » ; alors seulement la story arrive dans Plane, avec les ids de ses retours.',
		'Dans la conversation de l’application, le Product Owner demande « Quels thèmes montent ? » ; un outil lit les données de René, qui répond en citant les ids, vérifiés par le code.',
	],
	selfHosted: 'LLM auto-hébergé',
	stack: [
		['Graphes', 'LangGraph'],
		['Serveur LLM', 'le vôtre'],
		['Postgres', 'pgvector'],
		['Stockage', 'S3'],
	],
	feedback: 'retours clients',
	channels: ['E-mails', 'Intake', 'Commentaires', 'In-app'],
	surfaces: ['l’application du PO', 'console développeur', 'le backlog'],
	nav: ['Flux', 'Analyse', 'Priorisation', 'Stories'],
	rising: 'en hausse',
	requests: ['Export PDF du Gantt', 'Webhooks', 'Champs perso.'],
	judged: ['impact fort · effort M', 'impact moyen · effort S', 'impact faible · effort L'],
	toReview: 'à valider',
	given: 'Étant donné · Quand · Alors',
	approve: 'Valider et envoyer dans Plane',
	pushed: (ref) => `Envoyée dans Plane : ${ref}`,
	ask: 'Demander à René',
	legend: ['écrit par René', 'calculé par le code', 'décidé par vous'],
	beats: [
		'Tous les canaux, chaque message gardé une fois',
		'René lit et nomme ; le code regroupe',
		'René juge ; le code calcule le classement',
		'René rédige la story, preuves à l’appui',
		'Rien n’arrive dans Plane sans votre validation',
		'Demandez à René : chaque réponse cite ses preuves',
	],
};

export const PRODUCT_WORDS: Record<Lang, ProductWords> = { en, fr };
