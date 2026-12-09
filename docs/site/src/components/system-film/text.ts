// Words of the system film, English (the reference) and French. Labels in the drawing stay at three words or
// fewer; code names (graph nodes, tools, services) are never translated. Captions link to each block's page.

export type Lang = 'en' | 'fr';

export interface Chapter {
	title: string;
	steps: [string, string][]; // what fires, and what it does: the subtitle of each step, in order (scenes.ts STEPS)
	short: string; // the chapter button
	caption: string;
	href: string;
	link: string;
	transcript: string; // HTML: may hold <code>
}

export interface Words {
	// player
	figure: string;
	stage: string;
	chapters: string;
	play: string;
	pause: string;
	playLabel: string;
	pauseLabel: string;
	chapterLabel: (n: number, title: string) => string;
	transcript: string;
	stepsTitle: string;
	stepOf: (k: number, n: number) => string; // the step marker, for screen readers (in the transcript)
	stillNote: string;
	stillOne: string; // the same, for a single chapter
	stageOne: (title: string) => string; // a single chapter, on its own page
	seeAll: string;
	home: string; // the page holding the whole system film (« Start here »; the landing plays the product film)
	// every graph chapter
	activeModel: string; // under the model chip: the provider is a setting, not part of the drawing
	graphWord: string;
	graphFirst: boolean; // « graphe analyze » in French, "analyze graph" in English
	// the stack
	dockerStack: string;
	aiStack: string;
	s3: string;
	apiSub: string;
	singleEntry: string;
	signIn: string; // Authelia, in production only
	mailAny: string;
	planeAny: string[]; // lines
	modelServer: string;
	serverSub: string[]; // lines
	network: string;
	vectors: string;
	cloudMasked: string;
	// analyze: one e-mail, FB-612, through the four stages
	email: string;
	quote: string; // the customer's words: French in both languages
	vectorSize: string;
	sections: string;
	threeNeeds: string;
	requestTitle: string;
	sameNeed: string;
	themeGantt: string;
	themeWebhooks: string; // the landing's product film
	// prioritize
	riceOne: string;
	impactHigh: string;
	sizeM: string;
	riceFormula: string;
	riceSum: string;
	riceFacts: string;
	ceilingMust: string;
	plan: string;
	features: string;
	nextSprint: string;
	bugs: string;
	rationale: string;
	// a story
	twiceAtMost: string;
	userStory: string;
	points: string;
	waitsForPo: string;
	approved: string;
	workItem: string;
	// the assistant
	question: string;
	answer: string;
	wrongFigure: string;
	idsChecked: string;
	fallbackNote: string;
	// a change
	mergeTitle: string;
	apply: string;
	ignore: string;
	requests: string;
	kept: string;
	logged: string;
	resetLabel: string;
	undoLabel: string;
	chapterList: Chapter[];
}

const en: Words = {
	figure: 'The whole system, chapter by chapter: the stack, then analysis, prioritization, a story, the assistant and a change.',
	stage: 'Animated overview of René: six chapters, from the stack to the PO’s changes',
	chapters: 'Chapters',
	play: 'Play',
	pause: 'Pause',
	playLabel: 'Play the animation',
	pauseLabel: 'Pause the animation',
	chapterLabel: (n, title) => `Chapter ${n}: ${title}`,
	transcript: 'Transcript',
	stepsTitle: 'Step by step',
	stepOf: (k, n) => `Step ${k} of ${n}`,
	stillNote: 'Reduced motion: each chapter is shown as a still frame.',
	stillOne: 'Reduced motion: shown as a still frame.',
	stageOne: (title) => `Animation of René: ${title}`,
	seeAll: 'See the whole system',
	home: '/start/',
	activeModel: 'active model',
	graphWord: 'graph',
	graphFirst: false,
	dockerStack: 'Docker stack',
	aiStack: 'Models',
	s3: 'S3 storage',
	apiSub: 'FastAPI · LangGraph',
	singleEntry: 'single entry',
	signIn: 'sign-in · online',
	mailAny: 'or any e-mail provider',
	planeAny: ['or any backlog tool', 'with an intake'],
	modelServer: 'Model server',
	serverSub: ['self-hosted,', 'OpenAI-compatible', 'today: LM Studio', 'on a Mac mini'],
	network: 'network',
	vectors: 'embeddings · 768',
	cloudMasked: 'cloud · masked text only',
	email: 'e-mail',
	quote: '« le PDF coupe les dates »',
	vectorSize: '768 numbers',
	sections: '4 wiki sections',
	threeNeeds: '3 needs',
	requestTitle: 'Full Gantt PDF export',
	sameNeed: 'same need',
	themeGantt: 'Gantt PDF export',
	themeWebhooks: 'Webhooks',
	riceOne: 'RICE of one request',
	impactHigh: 'Impact · high',
	sizeM: 'Size · M',
	riceFormula: 'Reach × Impact × Confidence ÷ Effort',
	riceSum: '4 × 2 × 1 ÷ 5 = 1.6',
	riceFacts: '4 accounts · 3 of 4 criteria · size M',
	ceilingMust: 'ceiling · Must',
	plan: 'Plan · 3 sprints × 40 points = 120',
	features: 'Features · 96 points',
	nextSprint: 'next sprint · 32 points',
	bugs: 'Bugs · 24-point reserve, by severity',
	rationale: 'rationale: the model',
	twiceAtMost: '2 at most',
	userStory: 'User story',
	points: '5 pts',
	waitsForPo: 'waits for the PO',
	approved: 'approved',
	workItem: 'work item',
	question: 'Which themes are rising?',
	answer: 'Gantt PDF export is rising.',
	wrongFigure: '+40 %',
	idsChecked: 'ids checked',
	fallbackNote: 'refused twice: code asks a question',
	mergeTitle: 'Merge REQ-57 into REQ-41',
	apply: 'Apply',
	ignore: 'Ignore',
	requests: 'Requests',
	kept: 'kept by the PO',
	logged: 'change_log: the merge and its inverse',
	resetLabel: 'Reset analysis',
	undoLabel: 'Undo',
	chapterList: [
		{
			title: 'The stack',
			steps: [
				['Traefik', 'the single way in: each address routed to its service'],
				['Authelia', 'online, one sign-in checks every request before it goes on'],
				['copilot-web', 'the PO’s screens and the developer console, in Next.js'],
				['copilot-api', 'René itself: FastAPI, the LangGraph graphs, every computation'],
				['Postgres', 'rows, vectors and paused graph threads, in one database'],
				['silo', 'S3 storage shared with Plane: raw messages, exported stories'],
				['Mailpit', 'the support inbox; any e-mail provider could take its place'],
				['Plane', 'the backlog and its Intake; any such tool could do'],
				['model server', 'self-hosted, OpenAI-compatible: LM Studio on a Mac mini today'],
				['embeddings', 'vectors on that server, or in process; never a cloud'],
				['Mistral API', 'the cloud provider: personal data masked before it leaves'],
			],
			short: 'Stack',
			caption:
				'One Docker stack behind Traefik, and online behind Authelia’s sign-in. The models stay outside it: a self-hosted, OpenAI-compatible server for chat and embeddings, or the Mistral API, which only ever reads masked text.',
			href: '/core/stack/',
			link: 'Stack',
			transcript:
				'One <code>docker compose</code> stack. A request from the PO’s browser enters through Traefik, the only HTTP entry, which routes each address to its service: copilot-web, copilot-api, Plane, Mailpit and the storage console. Online, Authelia signs every visitor in first (forward authentication on every public route; it sets the <code>Remote-User</code> header the API reads). The request reaches <code>copilot-web</code> (Next.js: the PO’s screens and the developer console), then <code>copilot-api</code> (FastAPI and the LangGraph graphs, where every number is computed). copilot-api reaches each service it uses: Postgres with pgvector (rows, vectors and paused graph threads, in one database), silo (S3 storage shared with Plane), Mailpit (the support inbox; any e-mail provider could take its place) and Plane (Cadenza’s backlog with its Intake; any backlog tool with an intake could). The models stay outside the stack. The model server is self-hosted and OpenAI-compatible: LM Studio on a Mac mini today, running Gemma (<code>google/gemma-4-26b-a4b-qat</code>), and it can move to any machine. By default it also computes the embeddings (EmbeddingGemma, 768 numbers per text); computing them inside copilot-api with fastembed is a deliberate fallback, and no cloud API ever computes them. The Mistral API is the cloud provider: before a call leaves, copilot-api masks the personal data (people, organisations, e-mail addresses, phone numbers and URLs become placeholders such as <code>[PERSONNE_1]</code>) and restores it in the answer.',
		},
		{
			title: 'Analyze',
			steps: [
				['load_unread_feedback', 'an e-mail no model has read yet: feedback FB-612'],
				['read_feedback', 'the model finds one need and copies the customer’s quote'],
				['check_readings', 'code checks the quote is the customer’s words, verbatim'],
				['embed_needs', 'the need becomes a vector on our model server'],
				['retrieve_sections', 'code fetches the need’s 4 nearest wiki sections'],
				['judge_needs', 'the model judges it against them: a known limit'],
				['group_new_needs', 'code groups close needs: three become one request'],
				['write_requests', 'the model writes the request’s title from its needs'],
				['match_to_backlog', 'code shortlists Plane items; the model judges: same need'],
				['assign_to_themes', 'code joins the request to a saved theme, similarity ≥ 0.78'],
				['save_themes', 'one transaction: the theme now holds feedback FB-612'],
			],
			short: 'Analyze',
			caption:
				'One e-mail through the four stages: the model reads a need and its quote, code checks the quote; the need is judged against the wiki, becomes a request matched to the backlog, and the request joins a theme.',
			href: '/core/analysis/',
			link: 'The analysis graph',
			transcript:
				'The <code>analyze</code> run is four stages, each a graph of its own, followed here for one e-mail, FB-612. <code>read_new_feedback</code>: <code>load_unread_feedback</code>, <code>read_feedback</code> (the model finds the needs, 0 to 6 per feedback, each with 1 to 3 quotes copied from the text), <code>check_readings</code> (code refuses a need none of whose quotes is the customer’s words), <code>embed_needs</code> (a vector per need, on the self-hosted model server) and <code>save_readings</code>. <code>ground_needs</code>: <code>load_ungrounded_needs</code>, <code>retrieve_sections</code> (code fetches the need’s 4 nearest sections of the Cadenza wiki), <code>judge_needs</code> (the model gives a verdict; here a known limit, so the need asks for something) and <code>save_groundings</code>. <code>plan_requests</code>: <code>load_open_needs</code>, <code>attach_to_requests</code> (code), <code>group_new_needs</code> (code clusters close needs; here three become one request), <code>write_requests</code> (the model writes the request), <code>match_to_backlog</code> (code shortlists Plane work items, the model judges each; here CAD-57, the same need) and <code>save_requests</code>. <code>group_themes</code>: <code>load_unthemed_requests</code>, <code>assign_to_themes</code> (code joins the request to the saved theme it is closest to, at a similarity of at least 0.78), <code>group_new_themes</code>, <code>name_themes</code> (the model names a new theme) and <code>save_themes</code>, which links FB-612 to its theme. A stage that stops ends the run: nothing is grouped on a partial set.',
		},
		{
			title: 'Prioritize',
			steps: [
				['load_requests', 'every request, with its needs and the PO’s overrides'],
				['select_evidence', 'code picks what the model may read; never flagged feedback'],
				['assess_impact', 'the model judges Impact by the rubric: high, size M'],
				['score_rice', 'code: 4 accounts × 2 × 1 ÷ 5 points = 1.6'],
				['propose_moscow', 'the model proposes a MoSCoW ceiling from code’s facts'],
				['rank_requests', 'code fills 96 points: Must up to 60 %, then Should'],
				['cut_line', 'the next sprint: the plan’s head that fits 32 points'],
				['triage', 'bugs skip RICE: sorted S1 to S3, in the reserve'],
				['explain_ranks', 'the model explains each rank; code checks every figure'],
				['save_judgments', 'judgments saved, fingerprinted; reading the plan needs no model'],
			],
			short: 'Prioritize',
			caption:
				'The model judges Impact and proposes a ceiling; code computes RICE, fills the horizon by MoSCoW, draws the next-sprint line and sorts the bugs by severity. Every number is code’s.',
			href: '/core/prioritization/',
			link: 'The prioritize graph and the plan',
			transcript:
				'The <code>prioritize</code> graph: <code>load_requests</code> (every request with its needs, its stored judgment and the PO’s overrides), <code>select_evidence</code> (code chooses the needs the model may read, never a flagged feedback’s), <code>assess_impact</code> (the model: an Impact level by the strategy’s rubric and a T-shirt size), <code>score_rice</code> (code: Reach × Impact × Confidence ÷ Effort; in the method reference’s example, 4 accounts × 2 (high) × 1 ÷ 5 points (M) = 1.6), <code>propose_moscow</code> (the model: a MoSCoW ceiling from code’s facts), <code>rank_requests</code> (code places the plan), <code>explain_ranks</code> (the model writes 2 or 3 sentences of rationale; code checks every figure) and <code>save_judgments</code>. The plan covers 3 sprints of 40 points, 120 in all; 20 %, 24 points, is kept for bugs, so MoSCoW fills 96 points: Must at most 60 %, Must and Should at most 80 %. In the reference’s example, eight requests of 13 points all proposed Must become 4 Must, 1 Should, 2 Could and 1 Won’t. <code>cut_line</code> draws the next sprint: the head of the plan that fits 32 points, here the first two (26 points). <code>triage</code> sorts the bugs, never scored by RICE, by severity from S1 to S3. Reading the plan afterwards calls no model.',
		},
		{
			title: 'A story',
			steps: [
				['load_request', 'the request’s needs, most telling first; at most 8'],
				['draft', 'the model writes the story and its Gherkin criteria'],
				['invest_critic', 'the model rates the six INVEST criteria; code decides'],
				['revise', 'a ko criterion sends it back; 2 revisions at most'],
				['estimate', 'Fibonacci points against five reference stories: 5 points'],
				['review', 'interrupt(): the run is saved and waits for the PO'],
				['approve', 'her approval resumes it; code keeps the evidence ids'],
				['push_to_plane', 'one work item in Plane, once, even if run again'],
				['export', 'a Markdown copy of the story in storage'],
			],
			short: 'Story',
			caption: 'Draft, INVEST critique, estimate, then the graph stops on interrupt(). Only the PO’s approval sends the story to Plane, once.',
			href: '/core/stories/',
			link: 'The story graph',
			transcript:
				'The <code>stories</code> graph: <code>load_request</code> (the request’s needs, most telling first, at most 8, never a flagged feedback’s; a bug is refused), <code>draft</code> (the model writes the story and its Gherkin acceptance criteria), <code>invest_critic</code> (the model rates the six INVEST criteria ok, fragile or ko; code decides: a ko sends the story to <code>revise</code>, 2 times at most), <code>estimate</code> (Fibonacci points against the team’s five reference stories), then <code>review</code>, which only calls <code>interrupt()</code>: the run is saved in Postgres and waits for the PO. She approves, edits, rejects or asks for a new draft. Only after her approval does <code>approve</code> keep her words, with the evidence ids (FB-612, FB-640, FB-655) as code set them, and <code>push_to_plane</code> create the work item, once even if run again; <code>export</code> then saves the story as Markdown in storage. <code>reject</code> ends the run: nothing leaves René.',
		},
		{
			title: 'René, the assistant',
			steps: [
				['prepare', 'code adds the page, the selection and the objects named'],
				['agent', 'the model picks one tool: list_items, themes by trend'],
				['tools', 'code runs it; the result returns as delimited data'],
				['agent', 'the model reads the result: another tool, or the answer'],
				['answer', 'first answer: it cites a figure no tool returned'],
				['check_answer', 'code refuses it and sends its reasons back: one retry'],
				['answer', 'the retry cites only the themes and ids it read'],
				['check_answer', 'it passes; refused twice, code would ask a question instead'],
			],
			short: 'René',
			caption:
				'A question in the chat: the model picks a tool, code runs it. Code checks the answer: a figure or an id no tool returned is refused, and a second refusal hands over to code.',
			href: '/core/assistant/',
			link: 'The assistant graph',
			transcript:
				'The <code>assistant</code> graph: <code>prepare</code> (code: the PO’s message with the page, the selection and the objects her words name; a step of the guided analysis goes to <code>guide</code> and an ambiguous number to <code>clarify</code>, both answered by code), <code>agent</code> (the model picks one tool per round, at most 4 rounds), <code>tools</code> (code runs it and returns its result as delimited data), back to <code>agent</code>, then <code>answer</code> (the model writes the answer and the keys it cites). Here the tool is <code>list_items</code>, the themes sorted by trend, from René’s database; the default tools are <code>get_items</code>, <code>list_items</code>, <code>count_items</code>, <code>search</code>, <code>get_method</code>, <code>get_activity</code>, <code>simulate_ranking</code> and <code>draft_story</code>, and none writes to Plane. Code checks the answer (<code>check_answer</code>): the first attempt cites a figure no tool returned, so it is refused and its reasons go back to the model for one retry; the retry cites only what the tools returned (FB-612, FB-640, FB-655) and passes. Refused twice, the answer would be code’s own: a short question built from the objects of the turn.',
		},
		{
			title: 'Changes and undo',
			steps: [
				['propose_merge', 'in /organiser, René proposes merging REQ-57 into REQ-41'],
				['load_proposal', 'code loads the proposal as the card shows it'],
				['await_decision', 'interrupt(): nothing changes until the PO decides; she applies'],
				['apply_decision', 'one transaction: the needs move, REQ-57 goes, the inverse logged'],
				['reset', 'the analysis is reset; REQ-41, the PO’s, is kept'],
				['undo', 'the inverse, no model: REQ-57 returns with its needs'],
			],
			short: 'Changes',
			caption:
				'René proposes a merge; the changes graph waits at an interrupt() for the PO. Applied, it is logged with its inverse, survives a reset of the analysis and is undone with no model.',
			href: '/core/changes/',
			link: 'Changes and undo',
			transcript:
				'In the organising skill (<code>/organiser</code>), René’s <code>propose_merge</code> tool writes a proposal and nothing else: merge REQ-57 into REQ-41. The <code>changes</code> graph: <code>load_proposal</code> (code: the proposal as its card shows it), <code>await_decision</code> (only <code>interrupt()</code>: the PO decides on the card, Apply or Ignore, or by a typed « oui » or « non » that code reads) and <code>apply_decision</code> (code, one transaction: REQ-57’s needs move into REQ-41, REQ-57 is deleted, REQ-41 is marked as kept by the PO, and the change log keeps the entry with its inverse). No model is called in this graph. Later, a reset of the analysis clears what René derived (here REQ-63) and keeps what the PO shaped: REQ-41 and its needs. The PO then undoes the merge: code applies the inverse, with no model, and REQ-57 comes back with the same id and its needs.',
		},
	],
};

const fr: Words = {
	figure: 'Tout le système, chapitre par chapitre : la pile, puis l’analyse, la priorisation, une story, l’assistant et une modification.',
	stage: 'Vue d’ensemble animée de René : six chapitres, de la pile aux modifications de la PO',
	chapters: 'Chapitres',
	play: 'Lecture',
	pause: 'Pause',
	playLabel: 'Lancer l’animation',
	pauseLabel: 'Mettre l’animation en pause',
	chapterLabel: (n, title) => `Chapitre ${n} : ${title}`,
	transcript: 'Transcription',
	stepsTitle: 'Étape par étape',
	stepOf: (k, n) => `Étape ${k} sur ${n}`,
	stillNote: 'Animations réduites : chaque chapitre est montré en image fixe.',
	stillOne: 'Animations réduites : montré en image fixe.',
	stageOne: (title) => `Animation de René : ${title}`,
	seeAll: 'Voir tout le système',
	home: '/fr/start/',
	activeModel: 'modèle actif',
	graphWord: 'graphe',
	graphFirst: true,
	dockerStack: 'Pile Docker',
	aiStack: 'Modèles',
	s3: 'stockage S3',
	apiSub: 'FastAPI · LangGraph',
	singleEntry: 'entrée unique',
	signIn: 'connexion · en ligne',
	mailAny: 'ou toute messagerie',
	planeAny: ['ou tout outil de backlog', 'doté d’une Intake'],
	modelServer: 'Serveur de modèles',
	serverSub: ['auto-hébergé,', 'compatible OpenAI', 'aujourd’hui : LM Studio', 'sur un Mac mini'],
	network: 'réseau',
	vectors: 'embeddings · 768',
	cloudMasked: 'cloud · texte masqué',
	email: 'e-mail',
	quote: '« le PDF coupe les dates »',
	vectorSize: '768 nombres',
	sections: '4 sections du wiki',
	threeNeeds: '3 besoins',
	requestTitle: 'Export PDF complet du Gantt',
	sameNeed: 'même besoin',
	themeGantt: 'Export PDF du Gantt',
	themeWebhooks: 'Webhooks',
	riceOne: 'Le RICE d’une demande',
	impactHigh: 'Impact · fort',
	sizeM: 'Taille · M',
	riceFormula: 'Reach × Impact × Confidence ÷ Effort',
	riceSum: '4 × 2 × 1 ÷ 5 = 1,6',
	riceFacts: '4 comptes · 3 critères sur 4 · taille M',
	ceilingMust: 'plafond · Must',
	plan: 'Plan · 3 sprints × 40 points = 120',
	features: 'Fonctionnalités · 96 points',
	nextSprint: 'prochain sprint · 32 points',
	bugs: 'Bugs · réserve de 24 points, par gravité',
	rationale: 'explication : le modèle',
	twiceAtMost: '2 au plus',
	userStory: 'User story',
	points: '5 pts',
	waitsForPo: 'attend la PO',
	approved: 'approuvée',
	workItem: 'work item',
	question: 'Quels thèmes montent ?',
	answer: 'L’export PDF du Gantt monte.',
	wrongFigure: '+40 %',
	idsChecked: 'ids vérifiés',
	fallbackNote: 'deux refus : le code pose une question',
	mergeTitle: 'Fusionner REQ-57 dans REQ-41',
	apply: 'Appliquer',
	ignore: 'Ignorer',
	requests: 'Demandes',
	kept: 'gardée par la PO',
	logged: 'change_log : la fusion et son inverse',
	resetLabel: 'Réinitialiser l’analyse',
	undoLabel: 'Annuler',
	chapterList: [
		{
			title: 'La pile',
			steps: [
				['Traefik', 'l’unique porte d’entrée : chaque adresse mène à son service'],
				['Authelia', 'en ligne, une seule connexion contrôle chaque requête d’abord'],
				['copilot-web', 'les écrans de la PO et la console, en Next.js'],
				['copilot-api', 'René lui-même : FastAPI, les graphes LangGraph, tous les calculs'],
				['Postgres', 'lignes, vecteurs et graphes en pause, dans une base'],
				['silo', 'stockage S3 partagé avec Plane : messages bruts, stories exportées'],
				['Mailpit', 'la boîte du support ; toute messagerie pourrait la remplacer'],
				['Plane', 'le backlog et son Intake ; tout outil semblable conviendrait'],
				['serveur de modèles', 'auto-hébergé, compatible OpenAI : LM Studio sur un Mac mini aujourd’hui'],
				['embeddings', 'vecteurs sur ce serveur ou en local, jamais le cloud'],
				['API Mistral', 'le fournisseur cloud : données personnelles masquées avant l’envoi'],
			],
			short: 'Pile',
			caption:
				'Une pile Docker derrière Traefik et, en ligne, derrière la connexion Authelia. Les modèles restent en dehors : un serveur auto-hébergé compatible OpenAI pour le chat et les embeddings, ou l’API Mistral, qui ne lit jamais qu’un texte masqué.',
			href: '/fr/core/stack/',
			link: 'Stack',
			transcript:
				'Une seule pile <code>docker compose</code>. Une requête du navigateur de la PO entre par Traefik, l’unique entrée HTTP, qui mène chaque adresse à son service : copilot-web, copilot-api, Plane, Mailpit et la console du stockage. En ligne, Authelia connecte d’abord chaque visiteur (authentification déléguée sur chaque route publique ; elle pose l’en-tête <code>Remote-User</code> que lit l’API). La requête atteint <code>copilot-web</code> (Next.js : les écrans de la PO et la console développeur), puis <code>copilot-api</code> (FastAPI et les graphes LangGraph, où chaque nombre est calculé). copilot-api joint chaque service dont il a besoin : Postgres avec pgvector (lignes, vecteurs et fils de graphe en pause, dans une seule base), silo (le stockage S3 partagé avec Plane), Mailpit (la boîte du support ; toute messagerie pourrait la remplacer) et Plane (le backlog de Cadenza avec son Intake ; tout outil de backlog doté d’une intake conviendrait). Les modèles restent hors de la pile. Le serveur de modèles est auto-hébergé et compatible OpenAI : LM Studio sur un Mac mini aujourd’hui, avec Gemma (<code>google/gemma-4-26b-a4b-qat</code>), et il peut passer sur n’importe quelle machine. Par défaut, il calcule aussi les embeddings (EmbeddingGemma, 768 nombres par texte) ; les calculer dans copilot-api avec fastembed est un repli choisi exprès, et aucune API cloud ne les calcule jamais. L’API Mistral est le fournisseur cloud : avant qu’un appel parte, copilot-api masque les données personnelles (personnes, organisations, adresses e-mail, téléphones et URL deviennent des marqueurs comme <code>[PERSONNE_1]</code>) et les restitue dans la réponse.',
		},
		{
			title: 'Analyser',
			steps: [
				['load_unread_feedback', 'un e-mail qu’aucun modèle n’a encore lu : le retour FB-612'],
				['read_feedback', 'le modèle trouve un besoin, avec la citation du client'],
				['check_readings', 'le code vérifie que la citation est mot pour mot'],
				['embed_needs', 'le besoin devient un vecteur, sur notre serveur de modèles'],
				['retrieve_sections', 'le code trouve les 4 sections du wiki voisines'],
				['judge_needs', 'le modèle le juge face à elles : une limite connue'],
				['group_new_needs', 'le code regroupe les besoins proches : trois font une demande'],
				['write_requests', 'le modèle rédige le titre de la demande'],
				['match_to_backlog', 'le code présélectionne dans Plane ; le modèle juge : même besoin'],
				['assign_to_themes', 'le code rattache la demande à un thème, similarité ≥ 0,78'],
				['save_themes', 'une transaction : le thème contient désormais le retour FB-612'],
			],
			short: 'Analyser',
			caption:
				'Un e-mail à travers les quatre étapes : le modèle lit un besoin et sa citation, le code vérifie la citation ; le besoin est jugé face au wiki, devient une demande rapprochée du backlog, et la demande rejoint un thème.',
			href: '/fr/core/analysis/',
			link: 'Le graphe d’analyse',
			transcript:
				'L’exécution <code>analyze</code> compte quatre étapes, chacune un graphe à part, suivies ici pour un e-mail, FB-612. <code>read_new_feedback</code> : <code>load_unread_feedback</code>, <code>read_feedback</code> (le modèle trouve les besoins, 0 à 6 par retour, chacun avec 1 à 3 citations copiées du texte), <code>check_readings</code> (le code refuse un besoin dont aucune citation n’est la parole du client), <code>embed_needs</code> (un vecteur par besoin, sur le serveur de modèles auto-hébergé) et <code>save_readings</code>. <code>ground_needs</code> : <code>load_ungrounded_needs</code>, <code>retrieve_sections</code> (le code ramène les 4 sections du wiki de Cadenza les plus proches du besoin), <code>judge_needs</code> (le modèle rend un verdict ; ici une limite connue, le besoin demande donc quelque chose) et <code>save_groundings</code>. <code>plan_requests</code> : <code>load_open_needs</code>, <code>attach_to_requests</code> (le code), <code>group_new_needs</code> (le code regroupe les besoins proches ; ici trois font une demande), <code>write_requests</code> (le modèle rédige la demande), <code>match_to_backlog</code> (le code présélectionne des work items de Plane, le modèle juge chacun ; ici CAD-57, le même besoin) et <code>save_requests</code>. <code>group_themes</code> : <code>load_unthemed_requests</code>, <code>assign_to_themes</code> (le code rattache la demande au thème enregistré le plus proche, à une similarité d’au moins 0,78), <code>group_new_themes</code>, <code>name_themes</code> (le modèle nomme un nouveau thème) et <code>save_themes</code>, qui relie FB-612 à son thème. Une étape qui s’arrête termine l’exécution : rien n’est regroupé sur un ensemble partiel.',
		},
		{
			title: 'Prioriser',
			steps: [
				['load_requests', 'chaque demande, ses besoins et les corrections de la PO'],
				['select_evidence', 'le code choisit les preuves du modèle, jamais signalées'],
				['assess_impact', 'le modèle juge l’Impact selon la grille : fort, taille M'],
				['score_rice', 'le code : 4 comptes × 2 × 1 ÷ 5 points = 1,6'],
				['propose_moscow', 'le modèle propose un plafond MoSCoW, d’après les faits calculés'],
				['rank_requests', 'le code remplit 96 points : Must jusqu’à 60 %, puis Should'],
				['cut_line', 'prochain sprint : la tête du plan tenant en 32 points'],
				['triage', 'bugs hors RICE : triés de S1 à S3, en réserve'],
				['explain_ranks', 'le modèle explique chaque rang ; le code vérifie chaque chiffre'],
				['save_judgments', 'jugements enregistrés avec leur empreinte ; relire le plan sans modèle'],
			],
			short: 'Prioriser',
			caption:
				'Le modèle juge l’Impact et propose un plafond ; le code calcule RICE, remplit l’horizon par MoSCoW, trace la ligne du prochain sprint et trie les bugs par gravité. Chaque nombre vient du code.',
			href: '/fr/core/prioritization/',
			link: 'Le graphe de priorisation et le plan',
			transcript:
				'Le graphe <code>prioritize</code> : <code>load_requests</code> (chaque demande avec ses besoins, son jugement enregistré et les corrections de la PO), <code>select_evidence</code> (le code choisit les besoins que le modèle peut lire, jamais ceux d’un retour signalé), <code>assess_impact</code> (le modèle : un niveau d’Impact selon la grille de la stratégie et une taille en T-shirt), <code>score_rice</code> (le code : Reach × Impact × Confidence ÷ Effort ; dans l’exemple de la référence de la méthode, 4 comptes × 2 (fort) × 1 ÷ 5 points (M) = 1,6), <code>propose_moscow</code> (le modèle : un plafond MoSCoW d’après les faits du code), <code>rank_requests</code> (le code place le plan), <code>explain_ranks</code> (le modèle écrit 2 ou 3 phrases d’explication ; le code vérifie chaque chiffre) et <code>save_judgments</code>. Le plan couvre 3 sprints de 40 points, 120 en tout ; 20 %, soit 24 points, est gardé pour les bugs, et MoSCoW remplit donc 96 points : Must 60 % au plus, Must et Should 80 % au plus. Dans l’exemple de la référence, huit demandes de 13 points toutes proposées Must deviennent 4 Must, 1 Should, 2 Could et 1 Won’t. <code>cut_line</code> trace le prochain sprint : la tête du plan qui tient en 32 points, ici les deux premières (26 points). <code>triage</code> trie les bugs, jamais notés en RICE, par gravité de S1 à S3. Relire le plan ensuite n’appelle aucun modèle.',
		},
		{
			title: 'Une story',
			steps: [
				['load_request', 'les besoins les plus parlants d’abord, 8 au plus'],
				['draft', 'le modèle rédige la story et ses critères Gherkin'],
				['invest_critic', 'le modèle note les six critères INVEST ; le code tranche'],
				['revise', 'un critère ko la renvoie ; 2 révisions au plus'],
				['estimate', 'points Fibonacci face aux cinq stories de référence : 5 points'],
				['review', 'interrupt() : l’exécution est sauvegardée et attend la PO'],
				['approve', 'son accord relance le graphe ; ids de preuve intacts'],
				['push_to_plane', 'un seul work item dans Plane, même si relancé'],
				['export', 'une copie Markdown de la story dans le stockage'],
			],
			short: 'Story',
			caption:
				'Brouillon, critique INVEST, estimation, puis le graphe s’arrête sur interrupt(). Seule l’approbation de la PO envoie la story dans Plane, une seule fois.',
			href: '/fr/core/stories/',
			link: 'Le graphe des stories',
			transcript:
				'Le graphe <code>stories</code> : <code>load_request</code> (les besoins de la demande, les plus parlants d’abord, 8 au plus, jamais ceux d’un retour signalé ; un bug est refusé), <code>draft</code> (le modèle rédige la story et ses critères d’acceptation en Gherkin), <code>invest_critic</code> (le modèle note les six critères INVEST ok, fragile ou ko ; le code tranche : un ko renvoie la story à <code>revise</code>, 2 fois au plus), <code>estimate</code> (des points de Fibonacci face aux cinq stories de référence de l’équipe), puis <code>review</code>, qui ne fait qu’appeler <code>interrupt()</code> : l’exécution est sauvegardée dans Postgres et attend la PO. Elle approuve, modifie, rejette ou demande un nouveau brouillon. Ce n’est qu’après son approbation que <code>approve</code> garde ses mots, avec les ids de preuve (FB-612, FB-640, FB-655) tels que le code les a posés, et que <code>push_to_plane</code> crée le work item, une seule fois même relancé ; <code>export</code> enregistre ensuite la story en Markdown dans le stockage. <code>reject</code> termine l’exécution : rien ne sort de René.',
		},
		{
			title: 'René, l’assistant',
			steps: [
				['prepare', 'le code joint la page, la sélection, les objets nommés'],
				['agent', 'le modèle choisit un outil : list_items, thèmes par tendance'],
				['tools', 'le code l’exécute ; le résultat revient en données délimitées'],
				['agent', 'le modèle lit le résultat : autre outil, ou réponse'],
				['answer', 'première réponse : un chiffre qu’aucun outil n’a rendu'],
				['check_answer', 'le code la refuse et renvoie ses raisons : un essai'],
				['answer', 'le nouvel essai ne cite que ce qu’il a lu'],
				['check_answer', 'elle passe ; refusée deux fois, le code poserait une question'],
			],
			short: 'René',
			caption:
				'Une question dans la conversation : le modèle choisit un outil, le code l’exécute. Le code vérifie la réponse : un chiffre ou un id qu’aucun outil n’a rendu est refusé, et un second refus laisse la main au code.',
			href: '/fr/core/assistant/',
			link: 'Le graphe de l’assistant',
			transcript:
				'Le graphe <code>assistant</code> : <code>prepare</code> (le code : le message de la PO avec la page, la sélection et les objets que ses mots nomment ; une étape de l’analyse guidée part vers <code>guide</code> et un numéro ambigu vers <code>clarify</code>, tous deux traités par le code), <code>agent</code> (le modèle choisit un outil par tour, 4 tours au plus), <code>tools</code> (le code l’exécute et rend son résultat en données délimitées), retour à <code>agent</code>, puis <code>answer</code> (le modèle rédige la réponse et les clés qu’elle cite). Ici l’outil est <code>list_items</code>, les thèmes triés par tendance, dans la base de René ; les outils par défaut sont <code>get_items</code>, <code>list_items</code>, <code>count_items</code>, <code>search</code>, <code>get_method</code>, <code>get_activity</code>, <code>simulate_ranking</code> et <code>draft_story</code>, et aucun n’écrit dans Plane. Le code vérifie la réponse (<code>check_answer</code>) : le premier essai cite un chiffre qu’aucun outil n’a rendu, il est donc refusé et ses raisons repartent au modèle pour un nouvel essai ; celui-ci ne cite que ce que les outils ont rendu (FB-612, FB-640, FB-655) et passe. Refusée deux fois, la réponse serait celle du code : une courte question construite à partir des objets du tour.',
		},
		{
			title: 'Modifications et annulation',
			steps: [
				['propose_merge', 'dans /organiser, René propose de fusionner REQ-57 dans REQ-41'],
				['load_proposal', 'le code charge la proposition affichée sur la carte'],
				['await_decision', 'interrupt() : rien ne change avant la décision de la PO'],
				['apply_decision', 'une transaction : les besoins migrent, REQ-57 disparaît, l’inverse journalisé'],
				['reset', 'l’analyse est réinitialisée ; REQ-41, gardée par la PO, reste'],
				['undo', 'l’inverse, sans modèle : REQ-57 revient avec ses besoins'],
			],
			short: 'Modifications',
			caption:
				'René propose une fusion ; le graphe changes attend la PO sur un interrupt(). Appliquée, elle est journalisée avec son inverse, survit à une réinitialisation de l’analyse et s’annule sans modèle.',
			href: '/fr/core/changes/',
			link: 'Modifications et annulation',
			transcript:
				'Dans la compétence d’organisation (<code>/organiser</code>), l’outil <code>propose_merge</code> de René écrit une proposition et rien d’autre : fusionner REQ-57 dans REQ-41. Le graphe <code>changes</code> : <code>load_proposal</code> (le code : la proposition telle que sa carte la montre), <code>await_decision</code> (seulement <code>interrupt()</code> : la PO décide sur la carte, Appliquer ou Ignorer, ou par un « oui » ou un « non » tapé que le code lit) et <code>apply_decision</code> (le code, en une transaction : les besoins de REQ-57 passent dans REQ-41, REQ-57 est supprimée, REQ-41 est marquée comme gardée par la PO, et le journal des modifications garde l’entrée avec son inverse). Aucun modèle n’est appelé dans ce graphe. Plus tard, une réinitialisation de l’analyse efface ce que René a dérivé (ici REQ-63) et garde ce que la PO a façonné : REQ-41 et ses besoins. La PO annule ensuite la fusion : le code applique l’inverse, sans modèle, et REQ-57 revient avec le même id et ses besoins.',
		},
	],
};

export const WORDS: Record<Lang, Words> = { en, fr };
