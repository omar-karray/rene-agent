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
	stillNote: string;
	stillOne: string; // the same, for a single chapter
	stageOne: (title: string) => string; // a single chapter, on its own page
	seeAll: string;
	home: string;
	// drawing
	compose: string;
	s3: string;
	mail: string;
	planeServices: string;
	apiSub: string;
	singleEntry: string;
	dockerStack: string;
	aiStack: string;
	today: string; // the model the server runs today (google/gemma-4-26b-a4b-qat)
	anyServer: string[]; // lines
	network: string;
	cloudApi: string;
	cloudLocked: string[]; // lines
	activeModel: string;
	graphWord: string;
	graphFirst: boolean; // « graphe analyze » in French, "analyze graph" in English
	noModel: string;
	emails: string;
	intake: string;
	comments: string;
	inapp: string;
	inappSub: string;
	feedbackTable: string;
	rawArchive: string;
	inProcess: string;
	themeWebhooks: string;
	themeGantt: string;
	themeFields: string;
	rising: string;
	impactLevel: string;
	tshirt: string;
	ceiling: string;
	codeComputes: string;
	ranking: string;
	rationale: string;
	twiceAtMost: string;
	userStory: string;
	points: string;
	waitsForPo: string;
	approved: string;
	workItem: string;
	question: string;
	idsChecked: string;
	answer: string;
	evidence: string;
	chapterList: Chapter[];
}

const en: Words = {
	figure: 'The whole system in one minute: the stack, the inputs, then the three blocks and the assistant.',
	stage: 'Animated overview of René: six chapters, from the stack to the assistant',
	chapters: 'Chapters',
	play: 'Play',
	pause: 'Pause',
	playLabel: 'Play the animation',
	pauseLabel: 'Pause the animation',
	chapterLabel: (n, title) => `Chapter ${n}: ${title}`,
	transcript: 'Transcript',
	stepsTitle: 'Step by step',
	stillNote: 'Reduced motion: each chapter is shown as a still frame.',
	stillOne: 'Reduced motion: shown as a still frame.',
	stageOne: (title) => `Animation of René: ${title}`,
	seeAll: 'See the whole system',
	home: '/',
	compose: 'docker compose',
	s3: 'S3 storage',
	mail: 'test inbox',
	planeServices: '12 services',
	apiSub: 'graphs · embeddings',
	singleEntry: 'single entry',
	dockerStack: 'Docker stack',
	aiStack: 'AI stack',
	today: 'today: Gemma',
	anyServer: ['any server: Mac mini today,', 'a rented GPU tomorrow'],
	network: 'network',
	cloudApi: 'Mistral API · cloud',
	cloudLocked: ['cloud API: locked until', 'pseudonymization'],
	activeModel: 'active model',
	graphWord: 'graph',
	graphFirst: false,
	noModel: 'no model',
	emails: 'E-mails',
	intake: 'Tickets',
	comments: 'Comments',
	inapp: 'In-app',
	inappSub: 'widget drops',
	feedbackTable: 'feedback table',
	rawArchive: 'raw archive',
	inProcess: 'in-process',
	themeWebhooks: 'Webhooks',
	themeGantt: 'Gantt PDF export',
	themeFields: 'Custom fields',
	rising: 'Rising',
	impactLevel: 'Impact level',
	tshirt: 'T-shirt effort',
	ceiling: 'MoSCoW ceiling',
	codeComputes: 'code computes',
	ranking: 'Ranking',
	rationale: 'rationale: the model',
	twiceAtMost: '2 at most',
	userStory: 'User story',
	points: '5 pts',
	waitsForPo: 'waits for the PO',
	approved: 'approved',
	workItem: 'work item',
	question: 'Which themes are rising?',
	idsChecked: 'ids checked',
	answer: 'Gantt PDF export is rising.',
	evidence: 'Evidence: the feedback ids',
	chapterList: [
		{
			title: 'The stack',
			steps: [
				['Traefik', 'the single way in: each address is routed to its service'],
				['Postgres', 'data and vectors; beside it, silo stores files and Mailpit is the test inbox'],
				['Plane', 'the fictional company’s backlog: twelve containers, drawn as one brick'],
				['copilot-api', 'René itself: FastAPI and the LangGraph graphs, with copilot-web as its interface'],
				['fastembed', 'embeddings are computed inside copilot-api, never by a cloud API'],
				['LM Studio', 'the model runs on a server we control, reached over the network'],
				['Gemma ↔ Mistral', 'the model is swappable: Gemma today, an open-weight Mistral just as well'],
				['Mistral API', 'the cloud API stays locked until pseudonymization is built'],
			],
			short: 'Stack',
			caption:
				'One Docker stack behind Traefik. The model runs on a server we control: LM Studio on a Mac mini today, with Gemma or an open-weight Mistral. The Mistral cloud API stays locked until pseudonymization.',
			href: '/foundations/stack/',
			link: 'Stack and infrastructure',
			transcript:
				'One <code>docker compose</code> stack. Traefik is the only HTTP entry and routes to copilot-web, copilot-api, Plane, Mailpit and the storage console. Behind it: Postgres with pgvector, silo (S3 storage), Mailpit (the test inbox), Plane (12 services: the backlog), and René itself, <code>copilot-api</code> (FastAPI and the LangGraph graphs) and <code>copilot-web</code>. The model is a swappable provider, switched in Settings without a restart; what matters is who runs it. Self-hosted (René’s <code>local</code> provider): any OpenAI-compatible server we run, reached over the network; today LM Studio on a Mac mini running Gemma (<code>google/gemma-4-26b-a4b-qat</code>). The same server can run an open-weight Mistral model, and the server itself can be any machine, a rented GPU tomorrow: the text stays on infrastructure we control. Cloud API (the <code>mistral</code> provider, Mistral’s hosted API): a third party would receive the text, so it stays locked until pseudonymization is built. Embeddings are always computed inside copilot-api (fastembed), never by a cloud API.',
		},
		{
			title: 'The inputs',
			steps: [
				['fetch_*', 'four fetches run in parallel, one per channel; no model in this graph'],
				['normalize', 'one row per customer message; the team’s own Plane comments are skipped'],
				['dedupe', 'drops what is already stored, and the same words repeated across channels'],
				['upsert', 'inserts the new rows into the feedback table'],
				['attribute_relayed', 'a staff message relaying a customer is linked to the account it names'],
				['archive_raw', 'a copy of each new raw message goes to storage'],
			],
			short: 'Inputs',
			caption:
				'Four channels enter the ingest graph: e-mails, Intake tickets, Plane comments and in-app drops. Duplicates are dropped; the rest lands in Postgres. No model here.',
			href: '/product/pipeline/',
			link: 'The pipeline, step by step',
			transcript:
				'The <code>ingest</code> graph reads the four channels in parallel: <code>fetch_mailpit</code> (e-mails), <code>fetch_plane_intake</code> (Intake tickets), <code>fetch_plane_comments</code> (comments on work items) and <code>fetch_storage_drops</code> (the in-app widget’s drops in storage). Then <code>normalize</code>, <code>dedupe</code> (a second run inserts nothing), <code>upsert</code> into the <code>feedback</code> table, <code>attribute_relayed</code> (messages written by Cadenza’s own staff) and <code>archive_raw</code> (the raw payload, in storage). No model call at this step.',
		},
		{
			title: 'Understand',
			steps: [
				['load_unprocessed', 'loads the feedback no model has read yet'],
				['extract', 'the model reads one item per call: kind, urgency, key quote, requests'],
				['embed', 'fastembed turns each item into a vector, in-process: nothing goes to a cloud'],
				['assign_to_themes', 'code joins new items to an existing theme when they are close enough'],
				['cluster', 'code groups the items no theme holds yet; no model'],
				['name_themes', 'the model names each new theme: label, summary, user problem'],
				['save_themes', 'each theme is saved with its members as evidence'],
				['trends', 'code compares the last 14 days with the 14 before: one theme is rising'],
				['gather_requests', 'code makes one feature request per theme, and per need outside themes'],
				['match_backlog', 'code shortlists backlog items; the model says if one is the same need'],
				['write_requests', 'the model writes each request’s title and description'],
				['save_requests', 'requests are saved with their evidence and backlog matches'],
			],
			short: 'Understand',
			caption:
				'The model reads each item; embeddings stay local; code groups the themes and the model names them. The trend is computed by code: one theme is rising.',
			href: '/product/understand/',
			link: 'Understand the feedback',
			transcript:
				'The <code>analyze</code> graph: <code>load_unprocessed</code>, then <code>extract</code>, where the active model reads each item (kind, urgency, key quote, requests) as a validated object; <code>embed</code> computes the vectors in-process. <code>assign_to_themes</code> and <code>cluster</code> are code only; <code>name_themes</code> asks the model for each theme’s label and summary; <code>save_themes</code> keeps every member as evidence. Then feature requests: <code>gather_requests</code> (code), <code>match_backlog</code> (code shortlists, the model picks), <code>write_requests</code> (the model writes title and description), <code>save_requests</code>. Trends are computed by code when themes are read: the Gantt PDF export is the rising theme of the demo.',
		},
		{
			title: 'Prioritize',
			steps: [
				['collect_candidates', 'loads the feature requests analyze saved, with their evidence'],
				['select_evidence', 'code picks what the model reads: one account at a time, never flagged text'],
				['llm_assess', 'the model judges Impact against the strategy’s rubric and sizes the effort'],
				['score', 'code computes Reach, Confidence, Effort and RICE: no number comes from the model'],
				['propose_moscow', 'the model proposes a MoSCoW ceiling from the strategy and the facts'],
				['moscow', 'code ranks the requests and applies the capacity rule to the ceilings'],
				['explain', 'the model explains each rank in 3 to 5 sentences; code checks every figure'],
				['save_scores', 'judgments saved: from now on, code re-ranks without the model'],
			],
			short: 'Prioritize',
			caption:
				'The model judges Impact and proposes a MoSCoW ceiling; code computes RICE and applies the capacity rule; the model writes the rationale from the computed facts.',
			href: '/product/prioritize/',
			link: 'Prioritize the requests',
			transcript:
				'The <code>prioritize</code> graph: <code>collect_candidates</code>, <code>select_evidence</code> (what the model may read), <code>llm_assess</code> (the model: an Impact level from the strategy’s rubric and a T-shirt effort, with cited evidence), <code>score</code> (code: Reach, Confidence, Effort and RICE, in <code>scoring.py</code>), <code>propose_moscow</code> (the model: a MoSCoW ceiling), <code>moscow</code> (code: rank and the capacity rule), <code>explain</code> (the model: a short rationale, every figure checked) and <code>save_scores</code>. Every number is computed by code.',
		},
		{
			title: 'Formalize',
			steps: [
				['load_request', 'loads the request and its evidence; a bug never becomes a story'],
				['draft', 'the model writes the story and its Gherkin acceptance criteria'],
				['invest_critic', 'the model checks the story against INVEST, criterion by criterion'],
				['revise', 'a failed criterion sends it back for a rewrite, twice at most'],
				['estimate', 'the model estimates Fibonacci points against reference stories'],
				['review', 'the graph stops: interrupt() saves its state and waits for the PO'],
				['approve', 'the PO approves, edits or rejects; the evidence ids stay as code set them'],
				['push_to_plane', 'creates the work item in Plane, once, even if the step runs twice'],
				['export', 'saves the story as Markdown in storage'],
			],
			short: 'Formalize',
			caption:
				'Draft, INVEST critique, estimate, then the graph stops on interrupt(). Only the PO’s approval sends the story to Plane.',
			href: '/product/formalize/',
			link: 'Formalize the stories',
			transcript:
				'The <code>stories</code> graph: <code>load_request</code>, <code>draft</code> (the model writes the story and its Gherkin criteria), <code>invest_critic</code> (an INVEST verdict; a story with a failing criterion goes to <code>revise</code>, twice at most), <code>estimate</code> (Fibonacci points), then <code>review</code>, which only calls <code>interrupt()</code>: the run is saved in Postgres and waits for the PO. The PO edits, approves or rejects. Only after <code>approve</code> does <code>push_to_plane</code> create the work item (once, even if run twice), and <code>export</code> saves the story as Markdown in storage. <code>reject</code> ends the run: nothing leaves René.',
		},
		{
			title: 'René, the assistant',
			steps: [
				['prepare', 'code adds the PO’s question and notes the page and the selection'],
				['agent', 'the model picks one of the six tools, or none'],
				['tools', 'code runs get_themes, which reads the themes in Postgres'],
				['agent', 'the model reads the result: another tool, or the answer (four rounds at most)'],
				['answer', 'the model writes the reply and cites the feedback ids it rests on'],
				['check_answer', 'code refuses any id or figure the tools did not return'],
			],
			short: 'René',
			caption:
				'A question in the chat: the agent picks one of six tools, which reads the database. The answer cites feedback ids, and code checks each one.',
			href: '/product/assistant/',
			link: 'The assistant',
			transcript:
				'The <code>assistant</code> graph: <code>prepare</code> (code), <code>agent</code> (the model picks one tool per round, at most four rounds), <code>tools</code> (code runs it), then <code>answer</code> (the model writes the reply as a validated object). The six tools read René’s database: <code>search_feedback</code>, <code>get_themes</code>, <code>get_ranking</code>, <code>explain_item</code>, <code>get_bug_triage</code>, and <code>draft_story</code>, which starts a story that waits for the PO. Code refuses any feedback id or figure the tools did not return.',
		},
	],
};

const fr: Words = {
	figure: 'Tout le système en une minute : la pile, les entrées, puis les trois blocs et l’assistant.',
	stage: 'Vue d’ensemble animée de René : six chapitres, de la pile à l’assistant',
	chapters: 'Chapitres',
	play: 'Lecture',
	pause: 'Pause',
	playLabel: 'Lancer l’animation',
	pauseLabel: 'Mettre l’animation en pause',
	chapterLabel: (n, title) => `Chapitre ${n} : ${title}`,
	transcript: 'Transcription',
	stepsTitle: 'Étape par étape',
	stillNote: 'Animations réduites : chaque chapitre est montré en image fixe.',
	stillOne: 'Animations réduites : montré en image fixe.',
	stageOne: (title) => `Animation de René : ${title}`,
	seeAll: 'Voir tout le système',
	home: '/fr/',
	compose: 'docker compose',
	s3: 'stockage S3',
	mail: 'boîte de test',
	planeServices: '12 services',
	apiSub: 'graphes · embeddings',
	singleEntry: 'entrée unique',
	dockerStack: 'Pile Docker',
	aiStack: 'Pile IA',
	today: 'aujourd’hui : Gemma',
	anyServer: ['n’importe quel serveur :', 'le Mac mini aujourd’hui,', 'un GPU loué demain'],
	network: 'réseau',
	cloudApi: 'API Mistral · cloud',
	cloudLocked: ['API cloud : verrouillée', 'jusqu’à la pseudonymisation'],
	activeModel: 'modèle actif',
	graphWord: 'graphe',
	graphFirst: true,
	noModel: 'sans modèle',
	emails: 'E-mails',
	intake: 'Tickets',
	comments: 'Commentaires',
	inapp: 'In-app',
	inappSub: 'dépôts du widget',
	feedbackTable: 'table feedback',
	rawArchive: 'archive brute',
	inProcess: 'en local',
	themeWebhooks: 'Webhooks',
	themeGantt: 'Export PDF du Gantt',
	themeFields: 'Champs perso.',
	rising: 'En hausse',
	impactLevel: 'Niveau d’impact',
	tshirt: 'Effort (taille)',
	ceiling: 'Plafond MoSCoW',
	codeComputes: 'le code calcule',
	ranking: 'Classement',
	rationale: 'explication : le modèle',
	twiceAtMost: '2 au plus',
	userStory: 'User story',
	points: '5 pts',
	waitsForPo: 'attend le PO',
	approved: 'approuvée',
	workItem: 'work item',
	question: 'Quels thèmes montent ?',
	idsChecked: 'ids vérifiés',
	answer: 'L’export PDF du Gantt monte.',
	evidence: 'Preuves : les ids des retours',
	chapterList: [
		{
			title: 'La pile',
			steps: [
				['Traefik', 'l’unique porte d’entrée : chaque adresse mène à son service'],
				['Postgres', 'données et vecteurs ; silo garde les fichiers, Mailpit sert de boîte de test'],
				['Plane', 'le backlog de l’entreprise fictive : douze conteneurs, une seule brique'],
				['copilot-api', 'René lui-même : FastAPI et les graphes LangGraph, avec copilot-web pour interface'],
				['fastembed', 'les embeddings sont calculés dans copilot-api, jamais par une API cloud'],
				['LM Studio', 'le modèle tourne sur un serveur que nous maîtrisons, joint par le réseau'],
				['Gemma ↔ Mistral', 'le modèle s’échange : Gemma aujourd’hui, un Mistral open-weight tout aussi bien'],
				['API Mistral', 'l’API cloud reste verrouillée tant que la pseudonymisation n’existe pas'],
			],
			short: 'Pile',
			caption:
				'Une pile Docker derrière Traefik. Le modèle tourne sur un serveur que nous maîtrisons : LM Studio sur un Mac mini aujourd’hui, avec Gemma ou un Mistral open-weight. L’API cloud de Mistral reste verrouillée jusqu’à la pseudonymisation.',
			href: '/fr/foundations/stack/',
			link: 'Stack et infrastructure',
			transcript:
				'Une seule pile <code>docker compose</code>. Traefik est l’unique entrée HTTP et route vers copilot-web, copilot-api, Plane, Mailpit et la console du stockage. Derrière lui : Postgres avec pgvector, silo (le stockage S3), Mailpit (la boîte de test), Plane (12 services : le backlog), et René lui-même, <code>copilot-api</code> (FastAPI et les graphes LangGraph) et <code>copilot-web</code>. Le modèle est un fournisseur interchangeable, changé dans les Réglages sans redémarrage ; ce qui compte, c’est qui le fait tourner. Auto-hébergé (le fournisseur <code>local</code> de René) : n’importe quel serveur compatible OpenAI que nous faisons tourner, joint par le réseau ; aujourd’hui LM Studio sur un Mac mini, avec Gemma (<code>google/gemma-4-26b-a4b-qat</code>). Le même serveur peut faire tourner un modèle Mistral open-weight, et le serveur peut être n’importe quelle machine, un GPU loué demain : le texte reste sur une infrastructure que nous maîtrisons. API cloud (le fournisseur <code>mistral</code>, l’API hébergée de Mistral) : un tiers recevrait le texte, elle reste donc verrouillée tant que la pseudonymisation n’est pas construite. Les embeddings sont toujours calculés dans copilot-api (fastembed), jamais par une API cloud.',
		},
		{
			title: 'Les entrées',
			steps: [
				['fetch_*', 'quatre lectures en parallèle, une par canal ; aucun modèle dans ce graphe'],
				['normalize', 'une ligne par message client ; les commentaires Plane de l’équipe sont écartés'],
				['dedupe', 'écarte ce qui est déjà stocké, et les mêmes mots répétés d’un canal à l’autre'],
				['upsert', 'insère les nouvelles lignes dans la table feedback'],
				['attribute_relayed', 'un message de l’équipe qui relaie un client est rattaché au compte qu’il nomme'],
				['archive_raw', 'une copie de chaque nouveau message brut part dans le stockage'],
			],
			short: 'Entrées',
			caption:
				'Quatre canaux entrent dans le graphe ingest : e-mails, tickets Intake, commentaires Plane et dépôts in-app. Les doublons sont écartés ; le reste arrive dans Postgres. Aucun modèle ici.',
			href: '/fr/product/pipeline/',
			link: 'Le pipeline, étape par étape',
			transcript:
				'Le graphe <code>ingest</code> lit les quatre canaux en parallèle : <code>fetch_mailpit</code> (e-mails), <code>fetch_plane_intake</code> (tickets Intake), <code>fetch_plane_comments</code> (commentaires sur les work items) et <code>fetch_storage_drops</code> (les dépôts du widget in-app dans le stockage). Puis <code>normalize</code>, <code>dedupe</code> (un second passage n’insère rien), <code>upsert</code> dans la table <code>feedback</code>, <code>attribute_relayed</code> (les messages écrits par l’équipe de Cadenza) et <code>archive_raw</code> (le message brut, dans le stockage). Aucun appel au modèle à cette étape.',
		},
		{
			title: 'Comprendre',
			steps: [
				['load_unprocessed', 'charge les retours qu’aucun modèle n’a encore lus'],
				['extract', 'le modèle lit un retour par appel : nature, urgence, citation clé, demandes'],
				['embed', 'fastembed fait de chaque retour un vecteur, en local : rien ne part vers un cloud'],
				['assign_to_themes', 'le code rattache les nouveaux retours au thème existant dont ils sont assez proches'],
				['cluster', 'le code regroupe les retours qu’aucun thème ne contient encore ; aucun modèle'],
				['name_themes', 'le modèle nomme chaque nouveau thème : nom, résumé, problème utilisateur'],
				['save_themes', 'chaque thème est enregistré avec ses membres comme preuves'],
				['tendances', 'le code compare les 14 derniers jours aux 14 d’avant : un thème monte'],
				['gather_requests', 'le code crée une demande par thème, et par besoin hors thème'],
				['match_backlog', 'le code présélectionne le backlog ; le modèle dit si un item répond au même besoin'],
				['write_requests', 'le modèle rédige le titre et la description de chaque demande'],
				['save_requests', 'les demandes sont enregistrées avec leurs preuves et leurs liens au backlog'],
			],
			short: 'Comprendre',
			caption:
				'Le modèle lit chaque retour ; les embeddings restent locaux ; le code regroupe les thèmes et le modèle les nomme. La tendance est calculée par le code : un thème est en hausse.',
			href: '/fr/product/understand/',
			link: 'Comprendre les retours',
			transcript:
				'Le graphe <code>analyze</code> : <code>load_unprocessed</code>, puis <code>extract</code>, où le modèle actif lit chaque retour (nature, urgence, citation clé, demandes) sous forme d’objet validé ; <code>embed</code> calcule les vecteurs en local. <code>assign_to_themes</code> et <code>cluster</code> ne sont que du code ; <code>name_themes</code> demande au modèle le nom et le résumé de chaque thème ; <code>save_themes</code> garde chaque membre comme preuve. Puis les demandes : <code>gather_requests</code> (code), <code>match_backlog</code> (le code présélectionne, le modèle choisit), <code>write_requests</code> (le modèle rédige titre et description), <code>save_requests</code>. Les tendances sont calculées par le code à la lecture des thèmes : l’export PDF du Gantt est le thème en hausse de la démo.',
		},
		{
			title: 'Arbitrer',
			steps: [
				['collect_candidates', 'charge les demandes enregistrées par analyze, avec leurs preuves'],
				['select_evidence', 'le code choisit ce que lit le modèle : un compte à la fois, aucun texte signalé'],
				['llm_assess', 'le modèle juge l’impact selon la grille de la stratégie et estime l’effort'],
				['score', 'le code calcule Reach, Confidence, Effort et RICE : aucun nombre ne vient du modèle'],
				['propose_moscow', 'le modèle propose un plafond MoSCoW d’après la stratégie et les faits'],
				['moscow', 'le code classe les demandes et applique la règle de capacité aux plafonds'],
				['explain', 'le modèle explique chaque rang en 3 à 5 phrases ; le code vérifie chaque chiffre'],
				['save_scores', 'jugements enregistrés : désormais, le code reclasse sans le modèle'],
			],
			short: 'Arbitrer',
			caption:
				'Le modèle juge l’impact et propose un plafond MoSCoW ; le code calcule RICE et applique la règle de capacité ; le modèle rédige l’explication à partir des faits calculés.',
			href: '/fr/product/prioritize/',
			link: 'Arbitrer les priorités',
			transcript:
				'Le graphe <code>prioritize</code> : <code>collect_candidates</code>, <code>select_evidence</code> (ce que le modèle peut lire), <code>llm_assess</code> (le modèle : un niveau d’impact selon la grille de la stratégie et un effort en taille de T-shirt, avec preuves citées), <code>score</code> (le code : Reach, Confidence, Effort et RICE, dans <code>scoring.py</code>), <code>propose_moscow</code> (le modèle : un plafond MoSCoW), <code>moscow</code> (le code : rang et règle de capacité), <code>explain</code> (le modèle : une courte explication, chaque chiffre vérifié) et <code>save_scores</code>. Chaque nombre est calculé par le code.',
		},
		{
			title: 'Formaliser',
			steps: [
				['load_request', 'charge la demande et ses preuves ; un bug ne devient jamais une story'],
				['draft', 'le modèle rédige la story et ses critères d’acceptation Gherkin'],
				['invest_critic', 'le modèle passe la story au crible d’INVEST, critère par critère'],
				['revise', 'un critère en échec la renvoie à la réécriture, deux fois au plus'],
				['estimate', 'le modèle estime des points de Fibonacci face à des stories de référence'],
				['review', 'le graphe s’arrête : interrupt() sauvegarde son état et attend le PO'],
				['approve', 'le PO approuve, modifie ou rejette ; les ids de preuve restent ceux du code'],
				['push_to_plane', 'crée le work item dans Plane, une seule fois, même si l’étape est rejouée'],
				['export', 'enregistre la story en Markdown dans le stockage'],
			],
			short: 'Formaliser',
			caption:
				'Brouillon, critique INVEST, estimation, puis le graphe s’arrête sur interrupt(). Seule la validation du PO envoie la story dans Plane.',
			href: '/fr/product/formalize/',
			link: 'Formaliser les stories',
			transcript:
				'Le graphe <code>stories</code> : <code>load_request</code>, <code>draft</code> (le modèle rédige la story et ses critères Gherkin), <code>invest_critic</code> (un verdict INVEST ; une story qui échoue un critère passe par <code>revise</code>, deux fois au plus), <code>estimate</code> (des points de Fibonacci), puis <code>review</code>, qui ne fait qu’appeler <code>interrupt()</code> : l’exécution est sauvegardée dans Postgres et attend le PO. Le PO modifie, approuve ou rejette. Ce n’est qu’après <code>approve</code> que <code>push_to_plane</code> crée le work item (une seule fois, même relancé), puis <code>export</code> enregistre la story en Markdown dans le stockage. <code>reject</code> termine l’exécution : rien ne sort de René.',
		},
		{
			title: 'René, l’assistant',
			steps: [
				['prepare', 'le code ajoute la question du PO et note la page et la sélection'],
				['agent', 'le modèle choisit un des six outils, ou aucun'],
				['tools', 'le code exécute get_themes, qui lit les thèmes dans Postgres'],
				['agent', 'le modèle lit le résultat : un autre outil, ou la réponse (quatre tours au plus)'],
				['answer', 'le modèle rédige la réponse et cite les ids des retours sur lesquels elle repose'],
				['check_answer', 'le code refuse tout id ou chiffre que les outils n’ont pas rendu'],
			],
			short: 'René',
			caption:
				'Une question dans la conversation : l’agent choisit l’un de six outils, qui lit la base. La réponse cite les ids des retours, et le code vérifie chacun.',
			href: '/fr/product/assistant/',
			link: 'L’assistant',
			transcript:
				'Le graphe <code>assistant</code> : <code>prepare</code> (code), <code>agent</code> (le modèle choisit un outil par tour, quatre tours au plus), <code>tools</code> (le code l’exécute), puis <code>answer</code> (le modèle rédige la réponse sous forme d’objet validé). Les six outils lisent la base de René : <code>search_feedback</code>, <code>get_themes</code>, <code>get_ranking</code>, <code>explain_item</code>, <code>get_bug_triage</code>, et <code>draft_story</code>, qui lance une story en attente du PO. Le code refuse tout id de retour ou tout chiffre que les outils n’ont pas rendu.',
		},
	],
};

export const WORDS: Record<Lang, Words> = { en, fr };
