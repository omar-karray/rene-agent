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
	knowledgeIndex: string; // the second input's header, in the inputs chapter
	secondInput: string;
	wikiDocs: string;
	publicSites: string;
	inProcess: string;
	vectorSize: string; // under the matrix an embedding returns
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
	figure: 'The whole system, chapter by chapter: the stack, the inputs, then the three blocks and the assistant.',
	stage: 'Animated overview of René: six chapters, from the stack to the assistant',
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
	knowledgeIndex: 'knowledge index',
	secondInput: 'René’s second input',
	wikiDocs: 'wiki + docs',
	publicSites: 'public sites',
	inProcess: 'in-process',
	vectorSize: '768 numbers',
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
				['Traefik', 'the single way in: each address routed to its service'],
				['Postgres', 'our data and vectors, with pgvector; Plane keeps its own'],
				['silo', 'the S3 store, shared with Plane: raw messages, exported stories'],
				['Mailpit', 'the test inbox: customer e-mails arrive here'],
				['Plane', 'the fictional company’s backlog: twelve containers, one brick here'],
				['copilot-api', 'René itself: FastAPI and the LangGraph graphs'],
				['copilot-web', 'the PO’s interface, in Next.js, talking to copilot-api'],
				['fastembed', 'embeddings computed inside copilot-api, never by a cloud API'],
				['LM Studio', 'the model runs on a server we control'],
				['Gemma ↔ Mistral', 'a swappable model: Gemma today, an open-weight Mistral too'],
				['Mistral API', 'the cloud API stays locked until pseudonymization exists'],
			],
			short: 'Stack',
			caption:
				'One Docker stack behind Traefik. The model runs on a server we control: LM Studio on a Mac mini today, with Gemma or an open-weight Mistral. The Mistral cloud API stays locked until pseudonymization.',
			href: '/legacy/foundations/stack/',
			link: 'Stack and infrastructure',
			transcript:
				'One <code>docker compose</code> stack. Traefik is the only HTTP entry and routes to copilot-web, copilot-api, Plane, Mailpit and the storage console. Behind it: Postgres with pgvector, silo (S3 storage), Mailpit (the test inbox), Plane (12 services: the backlog), and René itself, <code>copilot-api</code> (FastAPI and the LangGraph graphs) and <code>copilot-web</code>. The model is a swappable provider, switched in Settings without a restart; what matters is who runs it. Self-hosted (René’s <code>local</code> provider): any OpenAI-compatible server we run, reached over the network; today LM Studio on a Mac mini running Gemma (<code>google/gemma-4-26b-a4b-qat</code>). The same server can run an open-weight Mistral model, and the server itself can be any machine, a rented GPU tomorrow: the text stays on infrastructure we control. Cloud API (the <code>mistral</code> provider, Mistral’s hosted API): a third party would receive the text, so it stays locked until pseudonymization is built. Embeddings are always computed inside copilot-api (fastembed), never by a cloud API.',
		},
		{
			title: 'The inputs',
			steps: [
				['fetch_*', 'four channels fetched in parallel; no model in this graph'],
				['normalize_messages', 'one row per customer message; team comments skipped'],
				['drop_duplicates', 'drops what is already stored, and repeats across channels'],
				['save_feedback', 'inserts the new rows into the feedback table'],
				['attribute_relayed', 'links a relayed message to the account it names'],
				['archive_payloads', 'a copy of each new raw message goes to storage'],
				['read_sections', 'second input: the wiki and this site, cut in sections'],
				['embed_sections', 'only new or changed sections become vectors, in process'],
			],
			short: 'Inputs',
			caption:
				'Four channels enter the ingest graph: e-mails, Intake tickets, Plane comments and in-app drops. Duplicates are dropped; the rest lands in Postgres. No model here. Beside them, René’s second input: the wiki and this site, as sections with vectors.',
			href: '/legacy/product/pipeline/',
			link: 'The pipeline, step by step',
			transcript:
				'The <code>ingest</code> graph reads the four channels in parallel: <code>fetch_mailpit</code> (e-mails), <code>fetch_plane_intake</code> (Intake tickets), <code>fetch_plane_comments</code> (comments on work items) and <code>fetch_storage_drops</code> (the in-app widget’s drops in storage). Then <code>normalize_messages</code>, <code>drop_duplicates</code> (a second run inserts nothing), <code>save_feedback</code> into the <code>feedback</code> table, <code>attribute_relayed</code> (messages written by Cadenza’s own staff) and <code>archive_payloads</code> (the raw payload, in storage). No model call at this step. Beside it, René’s second input, the knowledge index: <code>read_sections</code> cuts the Cadenza wiki and this site into sections and compares each one’s fingerprint with the table, <code>embed_sections</code> turns only the new or changed sections into vectors inside copilot-api (fastembed, no language model, no cloud), and <code>save_sections</code> stores them in the <code>knowledge_chunk</code> table, in one transaction. It refreshes itself when the API starts, only if the sites changed.',
		},
		{
			title: 'Understand',
			steps: [
				['load_unread_feedback', 'loads the feedback no model has read yet'],
				['read_feedback', 'one model call per item: kind, urgency, key quote, requests'],
				['embed_feedback', 'fastembed makes each item a vector, in-process, no cloud'],
				['assign_to_themes', 'code joins items to an existing theme if close enough'],
				['group_new_themes', 'code groups the items no theme holds yet; no model'],
				['name_themes', 'the model names each new theme: label, summary, problem'],
				['save_themes', 'each theme saved with its members as evidence'],
				['trends', 'code compares the last 14 days with the previous 14'],
				['plan_requests', 'code makes one request per theme, plus needs outside themes'],
				['match_to_backlog', 'code shortlists backlog items; the model judges if one matches'],
				['write_requests', 'the model writes each request’s title and description'],
				['save_requests', 'requests saved with their evidence and backlog matches'],
			],
			short: 'Understand',
			caption:
				'The model reads each item; embeddings stay local; code groups the themes and the model names them. The trend is computed by code: one theme is rising.',
			href: '/legacy/product/understand/',
			link: 'Understand the feedback',
			transcript:
				'The <code>analyze</code> graph: <code>load_unread_feedback</code>, then <code>read_feedback</code>, where the active model reads each item (kind, urgency, key quote, requests) as a validated object; <code>embed_feedback</code> computes the vectors in-process. <code>assign_to_themes</code> and <code>group_new_themes</code> are code only; <code>name_themes</code> asks the model for each theme’s label and summary; <code>save_themes</code> keeps every member as evidence. Then feature requests: <code>plan_requests</code> (code), <code>match_to_backlog</code> (code shortlists, the model picks), <code>write_requests</code> (the model writes title and description), <code>save_requests</code>. Trends are computed by code when themes are read: the Gantt PDF export is the rising theme of the demo.',
		},
		{
			title: 'Prioritize',
			steps: [
				['load_requests', 'loads the feature requests analyze saved, with their evidence'],
				['select_evidence', 'code picks the evidence the model reads; never flagged text'],
				['assess_impact', 'the model judges Impact by the strategy’s rubric, sizes effort'],
				['score_rice', 'code computes RICE: no number comes from the model'],
				['propose_moscow', 'the model proposes a MoSCoW ceiling from strategy and facts'],
				['rank_requests', 'code ranks the requests and applies the capacity rule'],
				['explain_ranks', 'the model explains each rank; code checks every figure'],
				['save_scores', 'judgments saved: from now on, code re-ranks without the model'],
			],
			short: 'Prioritize',
			caption:
				'The model judges Impact and proposes a MoSCoW ceiling; code computes RICE and applies the capacity rule; the model writes the rationale from the computed facts.',
			href: '/legacy/product/prioritize/',
			link: 'Prioritize the requests',
			transcript:
				'The <code>prioritize</code> graph: <code>load_requests</code>, <code>select_evidence</code> (what the model may read), <code>assess_impact</code> (the model: an Impact level from the strategy’s rubric and a T-shirt effort, with cited evidence), <code>score_rice</code> (code: Reach, Confidence, Effort and RICE, in <code>scoring.py</code>), <code>propose_moscow</code> (the model: a MoSCoW ceiling), <code>rank_requests</code> (code: rank and the capacity rule), <code>explain_ranks</code> (the model: a short rationale, every figure checked) and <code>save_scores</code>. Every number is computed by code.',
		},
		{
			title: 'Formalize',
			steps: [
				['load_request', 'loads the request and evidence; bugs never become stories'],
				['draft', 'the model writes the story and its Gherkin acceptance criteria'],
				['invest_critic', 'the model checks the story against INVEST, criterion by criterion'],
				['revise', 'a failed criterion sends it back; two rewrites at most'],
				['estimate', 'the model estimates Fibonacci points against reference stories'],
				['review', 'the graph stops on interrupt() and waits for the PO'],
				['approve', 'the PO approves, edits or rejects; evidence ids stay untouched'],
				['push_to_plane', 'creates the work item in Plane, once, even if rerun'],
				['export', 'saves the story as Markdown in storage'],
			],
			short: 'Formalize',
			caption:
				'Draft, INVEST critique, estimate, then the graph stops on interrupt(). Only the PO’s approval sends the story to Plane.',
			href: '/legacy/product/formalize/',
			link: 'Formalize the stories',
			transcript:
				'The <code>stories</code> graph: <code>load_request</code>, <code>draft</code> (the model writes the story and its Gherkin criteria), <code>invest_critic</code> (an INVEST verdict; a story with a failing criterion goes to <code>revise</code>, twice at most), <code>estimate</code> (Fibonacci points), then <code>review</code>, which only calls <code>interrupt()</code>: the run is saved in Postgres and waits for the PO. The PO edits, approves or rejects. Only after <code>approve</code> does <code>push_to_plane</code> create the work item (once, even if run twice), and <code>export</code> saves the story as Markdown in storage. <code>reject</code> ends the run: nothing leaves René.',
		},
		{
			title: 'René, the assistant',
			steps: [
				['prepare', 'code adds the PO’s question, the page and the selection'],
				['agent', 'the model picks one of six tools, or none'],
				['tools', 'code runs get_themes, which reads the themes in Postgres'],
				['agent', 'the model reads the result: another tool, or the answer'],
				['answer', 'the model replies, citing the feedback ids it rests on'],
				['check_answer', 'code rejects any id or figure absent from tool results'],
			],
			short: 'René',
			caption:
				'A question in the chat: the agent picks one of six tools, which reads the database. The answer cites feedback ids, and code checks each one.',
			href: '/legacy/product/assistant/',
			link: 'The assistant',
			transcript:
				'The <code>assistant</code> graph: <code>prepare</code> (code; it also fetches the objects the message names, « demande 34 », « #397 »), <code>agent</code> (the model picks one tool per round, at most four rounds), <code>tools</code> (code runs it), then <code>answer</code> (the model writes the reply as a validated object). The six tools read René’s database: <code>search_feedback</code>, <code>get_themes</code>, <code>get_ranking</code>, <code>get_object</code> (any object by its reference: a request with its rank and why), <code>get_bug_triage</code>, and <code>draft_story</code>, which starts a story that waits for the PO. Code refuses any feedback id or figure the tools did not return.',
		},
	],
};

const fr: Words = {
	figure: 'Tout le système, chapitre par chapitre : la pile, les entrées, puis les trois blocs et l’assistant.',
	stage: 'Vue d’ensemble animée de René : six chapitres, de la pile à l’assistant',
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
	knowledgeIndex: 'index de connaissances',
	secondInput: 'seconde entrée de René',
	wikiDocs: 'wiki + docs',
	publicSites: 'sites publics',
	inProcess: 'en local',
	vectorSize: '768 nombres',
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
				['Postgres', 'nos données et vecteurs, avec pgvector ; Plane a la sienne'],
				['silo', 'le stockage S3, partagé avec Plane : messages bruts, stories exportées'],
				['Mailpit', 'la boîte de test : les e-mails clients y arrivent'],
				['Plane', 'le backlog de l’entreprise fictive : douze conteneurs, une brique'],
				['copilot-api', 'René lui-même : FastAPI et les graphes LangGraph'],
				['copilot-web', 'l’interface du PO, en Next.js, branchée sur copilot-api'],
				['fastembed', 'embeddings calculés dans copilot-api, jamais par une API cloud'],
				['LM Studio', 'le modèle tourne sur un serveur que nous maîtrisons'],
				['Gemma ↔ Mistral', 'un modèle interchangeable : Gemma aujourd’hui, un Mistral open-weight aussi'],
				['API Mistral', 'l’API cloud reste verrouillée tant que la pseudonymisation manque'],
			],
			short: 'Pile',
			caption:
				'Une pile Docker derrière Traefik. Le modèle tourne sur un serveur que nous maîtrisons : LM Studio sur un Mac mini aujourd’hui, avec Gemma ou un Mistral open-weight. L’API cloud de Mistral reste verrouillée jusqu’à la pseudonymisation.',
			href: '/fr/legacy/foundations/stack/',
			link: 'Stack et infrastructure',
			transcript:
				'Une seule pile <code>docker compose</code>. Traefik est l’unique entrée HTTP et route vers copilot-web, copilot-api, Plane, Mailpit et la console du stockage. Derrière lui : Postgres avec pgvector, silo (le stockage S3), Mailpit (la boîte de test), Plane (12 services : le backlog), et René lui-même, <code>copilot-api</code> (FastAPI et les graphes LangGraph) et <code>copilot-web</code>. Le modèle est un fournisseur interchangeable, changé dans les Réglages sans redémarrage ; ce qui compte, c’est qui le fait tourner. Auto-hébergé (le fournisseur <code>local</code> de René) : n’importe quel serveur compatible OpenAI que nous faisons tourner, joint par le réseau ; aujourd’hui LM Studio sur un Mac mini, avec Gemma (<code>google/gemma-4-26b-a4b-qat</code>). Le même serveur peut faire tourner un modèle Mistral open-weight, et le serveur peut être n’importe quelle machine, un GPU loué demain : le texte reste sur une infrastructure que nous maîtrisons. API cloud (le fournisseur <code>mistral</code>, l’API hébergée de Mistral) : un tiers recevrait le texte, elle reste donc verrouillée tant que la pseudonymisation n’est pas construite. Les embeddings sont toujours calculés dans copilot-api (fastembed), jamais par une API cloud.',
		},
		{
			title: 'Les entrées',
			steps: [
				['fetch_*', 'quatre canaux lus en parallèle ; aucun modèle dans ce graphe'],
				['normalize_messages', 'une ligne par message client ; commentaires de l’équipe écartés'],
				['drop_duplicates', 'écarte le déjà stocké et les répétitions entre canaux'],
				['save_feedback', 'insère les nouvelles lignes dans la table feedback'],
				['attribute_relayed', 'rattache un message relayé au compte client qu’il nomme'],
				['archive_payloads', 'une copie de chaque nouveau message brut part au stockage'],
				['read_sections', 'seconde entrée : le wiki et ce site, découpés en sections'],
				['embed_sections', 'seules les sections nouvelles ou modifiées sont vectorisées, en local'],
			],
			short: 'Entrées',
			caption:
				'Quatre canaux entrent dans le graphe ingest : e-mails, tickets Intake, commentaires Plane et dépôts in-app. Les doublons sont écartés ; le reste arrive dans Postgres. Aucun modèle ici. À côté, la seconde entrée de René : le wiki et ce site, en sections avec leurs vecteurs.',
			href: '/fr/legacy/product/pipeline/',
			link: 'Le pipeline, étape par étape',
			transcript:
				'Le graphe <code>ingest</code> lit les quatre canaux en parallèle : <code>fetch_mailpit</code> (e-mails), <code>fetch_plane_intake</code> (tickets Intake), <code>fetch_plane_comments</code> (commentaires sur les work items) et <code>fetch_storage_drops</code> (les dépôts du widget in-app dans le stockage). Puis <code>normalize_messages</code>, <code>drop_duplicates</code> (un second passage n’insère rien), <code>save_feedback</code> dans la table <code>feedback</code>, <code>attribute_relayed</code> (les messages écrits par l’équipe de Cadenza) et <code>archive_payloads</code> (le message brut, dans le stockage). Aucun appel au modèle à cette étape. À côté, la seconde entrée de René, l’index de connaissances : <code>read_sections</code> découpe le wiki de Cadenza et ce site en sections et compare l’empreinte de chacune à la table, <code>embed_sections</code> ne transforme en vecteurs que les sections nouvelles ou modifiées, dans copilot-api (fastembed, sans modèle de langage, sans cloud), et <code>save_sections</code> les enregistre dans la table <code>knowledge_chunk</code>, en une transaction. Il se met à jour au démarrage de l’API, seulement si les sites ont changé.',
		},
		{
			title: 'Comprendre',
			steps: [
				['load_unread_feedback', 'charge les retours qu’aucun modèle n’a encore lus'],
				['read_feedback', 'un appel au modèle par retour : nature, urgence, citation, demandes'],
				['embed_feedback', 'fastembed fait de chaque retour un vecteur, en local'],
				['assign_to_themes', 'le code rattache un retour au thème existant assez proche'],
				['group_new_themes', 'le code regroupe les retours restés sans thème ; aucun modèle'],
				['name_themes', 'le modèle nomme chaque nouveau thème : nom, résumé, problème'],
				['save_themes', 'chaque thème est enregistré avec ses membres comme preuves'],
				['tendances', 'le code compare les 14 derniers jours aux 14 précédents'],
				['plan_requests', 'le code fait une demande par thème ou besoin isolé'],
				['match_to_backlog', 'le code présélectionne le backlog, le modèle tranche'],
				['write_requests', 'le modèle rédige titre et description de chaque demande'],
				['save_requests', 'demandes enregistrées avec leurs preuves et liens au backlog'],
			],
			short: 'Comprendre',
			caption:
				'Le modèle lit chaque retour ; les embeddings restent locaux ; le code regroupe les thèmes et le modèle les nomme. La tendance est calculée par le code : un thème est en hausse.',
			href: '/fr/legacy/product/understand/',
			link: 'Comprendre les retours',
			transcript:
				'Le graphe <code>analyze</code> : <code>load_unread_feedback</code>, puis <code>read_feedback</code>, où le modèle actif lit chaque retour (nature, urgence, citation clé, demandes) sous forme d’objet validé ; <code>embed_feedback</code> calcule les vecteurs en local. <code>assign_to_themes</code> et <code>group_new_themes</code> ne sont que du code ; <code>name_themes</code> demande au modèle le nom et le résumé de chaque thème ; <code>save_themes</code> garde chaque membre comme preuve. Puis les demandes : <code>plan_requests</code> (code), <code>match_to_backlog</code> (le code présélectionne, le modèle choisit), <code>write_requests</code> (le modèle rédige titre et description), <code>save_requests</code>. Les tendances sont calculées par le code à la lecture des thèmes : l’export PDF du Gantt est le thème en hausse de la démo.',
		},
		{
			title: 'Arbitrer',
			steps: [
				['load_requests', 'charge les demandes enregistrées par analyze, avec leurs preuves'],
				['select_evidence', 'le code choisit les preuves du modèle, sans texte signalé'],
				['assess_impact', 'le modèle juge l’impact selon la grille, estime l’effort'],
				['score_rice', 'le code calcule RICE : aucun nombre ne vient du modèle'],
				['propose_moscow', 'le modèle propose un plafond MoSCoW d’après stratégie et faits'],
				['rank_requests', 'le code classe et applique la règle de capacité'],
				['explain_ranks', 'le modèle explique chaque rang ; le code vérifie chaque chiffre'],
				['save_scores', 'jugements enregistrés : ensuite, le code reclasse sans le modèle'],
			],
			short: 'Arbitrer',
			caption:
				'Le modèle juge l’impact et propose un plafond MoSCoW ; le code calcule RICE et applique la règle de capacité ; le modèle rédige l’explication à partir des faits calculés.',
			href: '/fr/legacy/product/prioritize/',
			link: 'Arbitrer les priorités',
			transcript:
				'Le graphe <code>prioritize</code> : <code>load_requests</code>, <code>select_evidence</code> (ce que le modèle peut lire), <code>assess_impact</code> (le modèle : un niveau d’impact selon la grille de la stratégie et un effort en taille de T-shirt, avec preuves citées), <code>score_rice</code> (le code : Reach, Confidence, Effort et RICE, dans <code>scoring.py</code>), <code>propose_moscow</code> (le modèle : un plafond MoSCoW), <code>rank_requests</code> (le code : rang et règle de capacité), <code>explain_ranks</code> (le modèle : une courte explication, chaque chiffre vérifié) et <code>save_scores</code>. Chaque nombre est calculé par le code.',
		},
		{
			title: 'Formaliser',
			steps: [
				['load_request', 'charge la demande et ses preuves ; bugs exclus des stories'],
				['draft', 'le modèle rédige la story et ses critères Gherkin'],
				['invest_critic', 'le modèle passe la story au crible d’INVEST'],
				['revise', 'un critère en échec : réécriture, deux fois au plus'],
				['estimate', 'le modèle estime les points Fibonacci d’après des stories types'],
				['review', 'le graphe s’arrête sur interrupt() et attend le PO'],
				['approve', 'le PO approuve, modifie ou rejette ; ids de preuve intacts'],
				['push_to_plane', 'crée le work item dans Plane, une fois, même rejoué'],
				['export', 'enregistre la story en Markdown dans le stockage'],
			],
			short: 'Formaliser',
			caption:
				'Brouillon, critique INVEST, estimation, puis le graphe s’arrête sur interrupt(). Seule la validation du PO envoie la story dans Plane.',
			href: '/fr/legacy/product/formalize/',
			link: 'Formaliser les stories',
			transcript:
				'Le graphe <code>stories</code> : <code>load_request</code>, <code>draft</code> (le modèle rédige la story et ses critères Gherkin), <code>invest_critic</code> (un verdict INVEST ; une story qui échoue un critère passe par <code>revise</code>, deux fois au plus), <code>estimate</code> (des points de Fibonacci), puis <code>review</code>, qui ne fait qu’appeler <code>interrupt()</code> : l’exécution est sauvegardée dans Postgres et attend le PO. Le PO modifie, approuve ou rejette. Ce n’est qu’après <code>approve</code> que <code>push_to_plane</code> crée le work item (une seule fois, même relancé), puis <code>export</code> enregistre la story en Markdown dans le stockage. <code>reject</code> termine l’exécution : rien ne sort de René.',
		},
		{
			title: 'René, l’assistant',
			steps: [
				['prepare', 'le code joint page et sélection à la question'],
				['agent', 'le modèle choisit un des six outils, ou aucun'],
				['tools', 'le code exécute get_themes, qui lit les thèmes dans Postgres'],
				['agent', 'le modèle lit le résultat : autre outil, ou réponse'],
				['answer', 'le modèle répond en citant les ids des retours utilisés'],
				['check_answer', 'le code refuse ids et chiffres absents des résultats d’outils'],
			],
			short: 'René',
			caption:
				'Une question dans la conversation : l’agent choisit l’un de six outils, qui lit la base. La réponse cite les ids des retours, et le code vérifie chacun.',
			href: '/fr/legacy/product/assistant/',
			link: 'L’assistant',
			transcript:
				'Le graphe <code>assistant</code> : <code>prepare</code> (code ; il lit aussi les objets que le message nomme, « demande 34 », « #397 »), <code>agent</code> (le modèle choisit un outil par tour, quatre tours au plus), <code>tools</code> (le code l’exécute), puis <code>answer</code> (le modèle rédige la réponse sous forme d’objet validé). Les six outils lisent la base de René : <code>search_feedback</code>, <code>get_themes</code>, <code>get_ranking</code>, <code>get_object</code> (tout objet par sa référence : une demande avec son rang et pourquoi), <code>get_bug_triage</code>, et <code>draft_story</code>, qui lance une story en attente du PO. Le code refuse tout id de retour ou tout chiffre que les outils n’ont pas rendu.',
		},
	],
};

export const WORDS: Record<Lang, Words> = { en, fr };
