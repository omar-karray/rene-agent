// Words of the product film, the landing's short film (./product-scenes.ts), English (the reference) and French.
// Minimal and René-first: one short caption per step, named by what the Product Owner sees (« René reads »), never by
// a graph node; the code names live on the right, in the chapter's graph. The words shared with the system film (the
// graph header, the theme, the chat question and answer) come from ./text.ts, so the two films say them the same way.

import type { Chapter, Lang } from './text';

export interface ProductWords {
	figure: string;
	stage: string;
	selfHosted: string; // under « René », the chip: what it is
	builtWith: string; // the stack box's header, under the chip
	graphs: string; // the opening's header over René's five graphs, on the right
	stack: [string, string][]; // the stack's bricks: name, sub-line
	channels: string[]; // the four channels, on the left
	themeWebhooks: string; // the second theme (the first, the rising one, is ./text.ts themeGantt)
	requests: string[]; // the three ranked requests' titles (written by the model)
	judged: string[]; // the model's judgement of each request: impact and effort (AI-written: violet)
	waitsForYou: string; // at the PO's gate
	chapterList: Chapter[];
}

const en: ProductWords = {
	figure:
		'René in six short chapters: René is a language model you host, built on a small stack. Feedback arrives from every channel; René reads it into themes, code ranks the requests, René writes the story and waits for the Product Owner before anything reaches Plane; René answers questions, citing its evidence. On the right, the graph doing each step.',
	stage: 'Animated story of René, the Product Owners’ copilot: six chapters, from the feedback to the backlog',
	selfHosted: 'self-hosted LLM',
	builtWith: 'built with',
	graphs: 'its five graphs',
	stack: [
		['LLM server', 'yours'],
		['Postgres', 'pgvector'],
		['Storage', 'S3'],
		['Plane', 'backlog'],
	],
	channels: ['E-mails', 'Intake', 'Comments', 'In-app'],
	themeWebhooks: 'Webhooks',
	requests: ['Gantt PDF export', 'Webhooks', 'Custom fields'],
	judged: ['impact high · effort M', 'impact medium · effort S', 'impact low · effort L'],
	waitsForYou: 'waits for you',
	chapterList: [
		{
			title: 'René, a model you host',
			steps: [
				['René', 'a language model, on a server you host'],
				['Built with', 'Postgres + pgvector, storage, and Plane'],
			],
			short: 'René',
			caption:
				'René is a language model running on a server you host, built on a small stack: Postgres with pgvector, file storage, and Plane, where the backlog lives.',
			href: '/foundations/stack/',
			link: 'The stack',
			transcript:
				'René’s mark is the model chip: a self-hosted language model. Under it, the stack it is built with: the model server, Postgres with pgvector, S3 storage and Plane.',
		},
		{
			title: 'Every channel, one inbox',
			steps: [
				['Every channel', 'e-mails, tickets, comments, in-app messages'],
				['Kept once', 'repeats dropped; each message keeps its id'],
			],
			short: 'Collect',
			caption:
				'E-mails, Intake tickets, comments and in-app messages land in one place, each kept once, with its id. No model at this step.',
			href: '/product/pipeline/',
			link: 'The pipeline',
			transcript:
				'The <code>ingest</code> graph reads the four channels in parallel (<code>fetch_*</code>), drops the repeats and saves every new message once with its id (<code>save_feedback</code>); no model is called.',
		},
		{
			title: 'René understands',
			steps: [
				['René reads', 'the need in each message'],
				['Themes', 'code groups, René names; one is rising'],
			],
			short: 'Understand',
			caption:
				'René reads each message; code groups the alike into themes, René names them, and code finds the one rising.',
			href: '/product/understand/',
			link: 'Understand the feedback',
			transcript:
				'The <code>analyze</code> graph: the model reads each message as a validated object (<code>read_feedback</code>); code groups the messages into themes (<code>group_new_themes</code>) and the model names them (<code>name_themes</code>); the trend is computed by code.',
		},
		{
			title: 'Ranked, with reasons',
			steps: [
				['René judges', 'impact and effort, citing the feedback'],
				['Code ranks', 'RICE and the rank: no number from René'],
				['Why', 'René explains each rank, with its evidence'],
			],
			short: 'Prioritize',
			caption:
				'René judges impact and effort; code computes RICE and the rank; René explains each rank, citing its evidence.',
			href: '/product/prioritize/',
			link: 'Prioritize the requests',
			transcript:
				'The <code>prioritize</code> graph: the model judges (<code>assess_impact</code>), code computes every number (<code>score_rice</code>, <code>rank_requests</code>), then the model writes each rationale from the computed facts (<code>explain_ranks</code>).',
		},
		{
			title: 'A story, then your call',
			steps: [
				['René drafts', 'the user story and its acceptance criteria'],
				['Your call', 'René stops and waits for you'],
				['Plane', 'approved: into the backlog, with its evidence'],
			],
			short: 'Write',
			caption:
				'René drafts the user story, then stops. Only the Product Owner’s approval sends it to Plane, linked to its evidence.',
			href: '/product/formalize/',
			link: 'Formalize the stories',
			transcript:
				'The <code>stories</code> graph: draft, INVEST critique, estimate, then the run stops on <code>interrupt()</code> in <code>review</code> and waits for the Product Owner, who edits, approves or rejects. Only an approved story is pushed to Plane (<code>push_to_plane</code>).',
		},
		{
			title: 'Ask René',
			steps: [
				['You ask', '“Which themes are rising?”'],
				['René answers', 'from its data, citing ids code checks'],
			],
			short: 'Ask',
			caption:
				'Ask in the chat: René reads its own data with one of its tools and answers with the feedback ids it rests on; code checks each one.',
			href: '/product/assistant/',
			link: 'The assistant',
			transcript:
				'The <code>assistant</code> graph: <code>prepare</code>, then the model picks one of six tools, code runs it against René’s data (<code>tools</code>), and the answer cites feedback ids that code checks against the tool results (<code>answer</code>).',
		},
	],
};

const fr: ProductWords = {
	figure:
		'René en six courts chapitres : René est un modèle de langage que vous hébergez, construit sur une petite stack. Les retours arrivent de tous les canaux ; René les lit et en tire des thèmes, le code classe les demandes, René rédige la story et attend le Product Owner avant que rien n’arrive dans Plane ; René répond aux questions, preuves à l’appui. À droite, le graphe qui fait chaque étape.',
	stage: 'Histoire animée de René, le copilote des Product Owners : six chapitres, des retours au backlog',
	selfHosted: 'LLM auto-hébergé',
	builtWith: 'construit avec',
	graphs: 'ses cinq graphes',
	stack: [
		['Serveur LLM', 'le vôtre'],
		['Postgres', 'pgvector'],
		['Stockage', 'S3'],
		['Plane', 'backlog'],
	],
	channels: ['E-mails', 'Intake', 'Commentaires', 'In-app'],
	themeWebhooks: 'Webhooks',
	requests: ['Export PDF du Gantt', 'Webhooks', 'Champs perso.'],
	judged: ['impact fort · effort M', 'impact moyen · effort S', 'impact faible · effort L'],
	waitsForYou: 'vous attend',
	chapterList: [
		{
			title: 'René, un modèle que vous hébergez',
			steps: [
				['René', 'un modèle de langage, sur votre serveur'],
				['Construit avec', 'Postgres + pgvector, du stockage et Plane'],
			],
			short: 'René',
			caption:
				'René est un modèle de langage qui tourne sur un serveur que vous hébergez, construit sur une petite stack : Postgres avec pgvector, un stockage de fichiers, et Plane, où vit le backlog.',
			href: '/fr/foundations/stack/',
			link: 'La stack',
			transcript:
				'La marque de René est la puce du modèle : un modèle de langage auto-hébergé. Dessous, la stack sur laquelle il est construit : le serveur du modèle, Postgres avec pgvector, un stockage S3 et Plane.',
		},
		{
			title: 'Tous les canaux, une seule boîte',
			steps: [
				['Tous les canaux', 'e-mails, tickets, commentaires, messages in-app'],
				['Gardé une fois', 'doublons écartés ; chaque message garde son id'],
			],
			short: 'Collecter',
			caption:
				'E-mails, tickets Intake, commentaires et messages in-app arrivent au même endroit, chacun gardé une fois, avec son id. Aucun modèle à cette étape.',
			href: '/fr/product/pipeline/',
			link: 'Le pipeline',
			transcript:
				'Le graphe <code>ingest</code> lit les quatre canaux en parallèle (<code>fetch_*</code>), écarte les doublons et enregistre chaque nouveau message une fois avec son id (<code>save_feedback</code>) ; aucun modèle n’est appelé.',
		},
		{
			title: 'René comprend',
			steps: [
				['René lit', 'le besoin dans chaque message'],
				['Thèmes', 'le code regroupe, René nomme ; un monte'],
			],
			short: 'Comprendre',
			caption:
				'René lit chaque message ; le code regroupe les retours semblables en thèmes, René les nomme, et le code repère celui qui monte.',
			href: '/fr/product/understand/',
			link: 'Comprendre les retours',
			transcript:
				'Le graphe <code>analyze</code> : le modèle lit chaque message sous forme d’objet validé (<code>read_feedback</code>) ; le code regroupe les messages en thèmes (<code>group_new_themes</code>) et le modèle les nomme (<code>name_themes</code>) ; la tendance est calculée par le code.',
		},
		{
			title: 'Classé, avec ses raisons',
			steps: [
				['René juge', 'impact et effort, retours à l’appui'],
				['Le code classe', 'RICE et rang : aucun chiffre de René'],
				['Pourquoi', 'René explique chaque rang, preuves à l’appui'],
			],
			short: 'Arbitrer',
			caption:
				'René juge l’impact et l’effort ; le code calcule RICE et le rang ; René explique chaque rang, preuves à l’appui.',
			href: '/fr/product/prioritize/',
			link: 'Arbitrer les priorités',
			transcript:
				'Le graphe <code>prioritize</code> : le modèle juge (<code>assess_impact</code>), le code calcule chaque nombre (<code>score_rice</code>, <code>rank_requests</code>), puis le modèle rédige chaque explication à partir des faits calculés (<code>explain_ranks</code>).',
		},
		{
			title: 'Une story, puis votre feu vert',
			steps: [
				['René rédige', 'la user story et ses critères d’acceptation'],
				['Votre décision', 'René s’arrête et vous attend'],
				['Plane', 'validée : dans le backlog, avec ses preuves'],
			],
			short: 'Rédiger',
			caption:
				'René rédige la user story, puis s’arrête. Seule la validation du Product Owner l’envoie dans Plane, reliée à ses preuves.',
			href: '/fr/product/formalize/',
			link: 'Formaliser les stories',
			transcript:
				'Le graphe <code>stories</code> : brouillon, critique INVEST, estimation, puis l’exécution s’arrête sur <code>interrupt()</code> dans <code>review</code> et attend le Product Owner, qui modifie, valide ou rejette. Seule une story validée part dans Plane (<code>push_to_plane</code>).',
		},
		{
			title: 'Demandez à René',
			steps: [
				['Vous demandez', '« Quels thèmes montent ? »'],
				['René répond', 'cite ses preuves, vérifiées par le code'],
			],
			short: 'Demander',
			caption:
				'Posez une question dans la conversation : René lit ses propres données avec l’un de ses outils et répond avec les ids des retours sur lesquels il s’appuie ; le code vérifie chacun.',
			href: '/fr/product/assistant/',
			link: 'L’assistant',
			transcript:
				'Le graphe <code>assistant</code> : <code>prepare</code>, puis le modèle choisit l’un de six outils, le code l’exécute sur les données de René (<code>tools</code>), et la réponse cite des ids de retours que le code vérifie dans les résultats des outils (<code>answer</code>).',
		},
	],
};

export const PRODUCT_WORDS: Record<Lang, ProductWords> = { en, fr };
