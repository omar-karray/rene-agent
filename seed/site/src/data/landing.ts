// Every word of the Cadenza product page (src/pages/index.astro) lives here, so copy can change without touching
// markup. Cadenza is a FICTIONAL company: each claim below must match the canon (seed/world/company.yaml,
// product.yaml) and the wiki pages it links to. No figure that the canon does not state; plans and prices come from
// company.yaml `plans`. Every `href` points at a page of this site (checked after each build, see seed/site/README.md).

/** One screenshot component per feature row (src/components/shots/). */
export type ShotId = 'kanban' | 'gantt' | 'sprints' | 'reporting' | 'mobile' | 'integrations';

export interface Feature {
	/** In-page anchor, also used by the top bar for Mobile and Intégrations. */
	id: string;
	/** Module name, shown above the punchline. */
	eyebrow: string;
	/** The punchline (h3). */
	title: string;
	text: string;
	/** Short facts, each one a feature listed in product.yaml for the module. */
	points: string[];
	/** The wiki page of the module. */
	href: string;
	shot: ShotId;
	/** Accessible description of the screenshot (it is an SVG mock-up, read as one image). */
	shotLabel: string;
}

export interface Highlight {
	title: string;
	text: string;
	/** Shown as a small mono tag after the title, e.g. « bêta ». */
	tag?: string;
	href?: string;
}

export interface Plan {
	/** company.yaml `plans[].name`. */
	name: string;
	/** Display price, from company.yaml (`price_per_seat_eur`, null → « Sur devis »). */
	price: string;
	unit: string;
	/** company.yaml `plans[].includes`, in plain words; only what is delivered (never SSO or the audit log). */
	includes: string[];
}

export const nav = [
	{ label: 'Spart AI', href: '#spart-ai' },
	{ label: 'Fonctionnalités', href: '#fonctionnalites' },
	{ label: 'Mobile', href: '#mobile' },
	{ label: 'Intégrations', href: '#integrations' },
	{ label: 'Tarifs', href: '#tarifs' },
] as const;

export const wikiHref = '/wiki/';

export const hero = {
	// The latest release in the canon (company.yaml `releases`, 4.13).
	news: {
		label: 'Version 4.13',
		text: 'Automatisations et portail client pour tous',
		href: '/notes-de-version/notes-de-version-4-13/',
	},
	// company.yaml `tagline`.
	title: 'Le bon tempo pour vos projets.',
	// company.yaml `pitch`.
	lead: 'Tableaux Kanban, listes, vue Gantt, sprints et intégrations : Cadenza réunit le travail de toute l’équipe, de 5 à 2 000 personnes.',
	// « Essayer » is a non-functional anchor: Cadenza does not exist, it leads to the plans.
	primary: { label: 'Essayer', href: '#tarifs' },
	secondary: { label: 'Lire le wiki', href: wikiHref },
	shotLabel:
		'Capture de Cadenza : le tableau Kanban du projet « Refonte du site vitrine », avec la fiche d’une tâche ouverte, ses sous-tâches et un commentaire qui mentionne un collègue.',
};

// The built-in AI assistant, its own section right after the hero (product.yaml `spart_ai`, wiki page « Assistant
// Spart AI »). Only what the canon says: beta since 4.10, Business and Enterprise, off until an admin turns it on for
// the workspace, the user's rights, cites tasks and says when it does not know, suggestions applied only once
// validated, French or English, content not used for training, attachments not read. No hosting or location claim.
export const spartAi = {
	id: 'spart-ai',
	eyebrow: 'Assistant Spart AI · bêta',
	title: 'Une question sur le projet, une réponse qui cite ses tâches.',
	text: 'Ouvert depuis un projet ou une tâche, Spart AI lit les tâches et les commentaires que vous pouvez voir. Il dit quand il ne trouve pas, et ne modifie rien sans votre validation.',
	points: [
		'Résume une tâche et son fil de commentaires',
		'Rédige ou reformule une description',
		'Répond sur l’avancement en citant les tâches',
		'Suggère un responsable et une échéance, à valider',
	],
	fineprint: [
		'En bêta depuis la 4.10, pour les offres Business et Enterprise. Un administrateur l’active pour l’espace de travail.',
		'Répond en français ou en anglais. Vos contenus ne servent pas à entraîner de modèle ; les pièces jointes ne sont pas lues.',
	],
	href: '/produit/module-assistant-spart-ai/',
	linkLabel: 'Lire la fiche Spart AI',
	shotLabel:
		'Capture de Cadenza : la liste des tâches du projet « Refonte du site vitrine » avec le panneau Spart AI ouvert. À la question « Qu’est-ce qui bloque la mise en ligne ? », Spart AI répond en citant les tâches WEB-29, WEB-18 et WEB-24, précise qu’il ne trouve pas de date de mise en ligne dans le projet, et propose pour la tâche WEB-31 une responsable et une échéance, avec un bouton « Appliquer ».',
};

export const featuresIntro = {
	title: 'Une seule source de vérité, plusieurs façons de la lire.',
	text: 'Chaque tâche a un responsable, une échéance, des étiquettes et ses sous-tâches. Le tableau, la frise, le sprint et les rapports en sont des vues : rien à ressaisir.',
};

export const features: Feature[] = [
	{
		id: 'kanban',
		eyebrow: 'Tableaux Kanban',
		title: 'Le travail du jour, colonne par colonne.',
		text: 'Glissez une carte, son statut suit. Les limites WIP signalent la colonne qui déborde avant qu’elle ne bloque l’équipe.',
		points: ['Colonnes par statut', 'Glisser-déposer', 'Filtres par responsable', 'Limites WIP'],
		href: '/produit/module-tableaux-kanban/',
		shot: 'kanban',
		shotLabel:
			'Capture du tableau Kanban « Tournées de maintenance » : quatre colonnes, la colonne « En intervention » à sa limite WIP de 4 cartes, une carte en cours de déplacement.',
	},
	{
		id: 'gantt',
		eyebrow: 'Vue Gantt',
		title: 'Tout le planning sur une seule frise.',
		text: 'Tâches et jalons sur la même ligne de temps, au zoom semaine ou mois. Un clic exporte l’écran en image pour le point d’avancement client.',
		points: ['Frise des tâches', 'Jalons', 'Zoom semaine ou mois', 'Export en image PNG'],
		href: '/produit/module-vue-gantt/',
		shot: 'gantt',
		shotLabel:
			'Capture de la vue Gantt du projet « Prototype capteur v2 » : six tâches sur huit semaines, deux jalons et le bouton « Exporter en image ».',
	},
	{
		id: 'sprints',
		eyebrow: 'Sprints et backlog',
		title: 'Deux semaines, un engagement, des points.',
		text: 'Classez le backlog par priorité, estimez en points, engagez le sprint. La vélocité montre ce que l’équipe tient vraiment.',
		points: ['Backlog priorisé', 'Sprints de 2 semaines', 'Estimation en points', 'Vélocité'],
		href: '/produit/module-sprints-et-backlog/',
		shot: 'sprints',
		shotLabel:
			'Capture d’un sprint de deux semaines : cinq tâches engagées pour 23 points au-dessus du backlog priorisé, et la vélocité des six derniers sprints.',
	},
	{
		id: 'rapports',
		eyebrow: 'Tableaux de bord',
		title: 'Où en est chaque projet. Qui porte quoi.',
		text: 'L’avancement par projet et la charge par personne, à jour sans relance. Les données partent en CSV quand il faut les retravailler.',
		points: ['Avancement par projet', 'Charge par personne', 'Export CSV'],
		href: '/produit/module-tableaux-de-bord-et-rapports/',
		shot: 'reporting',
		shotLabel:
			'Capture du tableau de bord : l’avancement de quatre projets en pourcentage et le nombre de tâches ouvertes par personne.',
	},
	{
		id: 'mobile',
		eyebrow: 'Applications mobiles',
		title: 'Le planning suit l’équipe sur le terrain.',
		text: 'Sur iOS, Android et iPad : consultez et mettez à jour vos tâches, joignez les photos prises sur place, recevez les notifications push dès qu’une tâche vous est assignée.',
		points: ['iOS et Android', 'Application iPad', 'Photos jointes aux tâches', 'Notifications push'],
		href: '/produit/module-applications-mobiles/',
		shot: 'mobile',
		shotLabel:
			'Capture de l’application mobile : une intervention avec sa liste de contrôle et trois photos jointes, et une notification push d’une nouvelle tâche assignée.',
	},
	{
		id: 'integrations',
		eyebrow: 'Intégrations, API et MCP',
		title: 'Branché sur vos outils, ouvert à vos assistants.',
		text: 'Les notifications partent dans Slack ou Discord, les fichiers arrivent de Google Drive, vos projets Trello, Jira et Asana s’importent. L’API REST, les webhooks signés et le serveur MCP ouvrent Cadenza à vos scripts et à vos assistants IA.',
		points: ['API REST v2', 'Webhooks signés', 'Serveur MCP en bêta', 'Import Trello, Jira, Asana'],
		href: '/produit/module-api-webhooks-et-serveur-mcp/',
		shot: 'integrations',
		shotLabel:
			'Capture d’un webhook Cadenza signé, envoyé au changement de statut d’une tâche, et d’un assistant IA qui crée une tâche par le serveur MCP.',
	},
];

/** Text marks only: no third-party logo. product.yaml `integrations` and `api`. */
export const integrations = {
	title: 'Se branche sur',
	items: [
		{ name: 'Slack', note: 'notifications' },
		{ name: 'Discord', note: 'notifications' },
		{ name: 'Google Drive', note: 'pièces jointes' },
		{ name: 'Trello', note: 'import' },
		{ name: 'Jira', note: 'import' },
		{ name: 'Asana', note: 'import' },
		{ name: 'GitHub', note: 'en cours' },
		{ name: 'API REST', note: 'v2' },
		{ name: 'Webhooks', note: 'signés' },
		{ name: 'MCP', note: 'bêta' },
	],
	href: '/produit/module-integrations/',
};

// ── Nouveautés 4.13 ──────────────────────────────────────────────────────────────────────────────────────────────
// The latest releases (company.yaml `releases`, product.yaml, the wiki's release notes and module pages): 4.13 first,
// then what earlier releases opened in beta. The section renders only when `items` is not empty. `tag` is the release
// or the status (« bêta »); a figure appears only if the canon states it.
export const nouveautes: { version: string; title: string; text: string; href: string; items: Highlight[] } = {
	version: '4.13',
	title: 'Nouveau dans Cadenza',
	text: 'La version 4.13 ouvre à tous les automatisations et le portail client, testés en bêta depuis la 4.12.',
	href: '/notes-de-version/notes-de-version-4-13/',
	items: [
		{
			title: 'Automatisations',
			tag: '4.13',
			text: 'Quand une tâche change, si elle remplit vos conditions, Cadenza agit : déplacer, assigner, étiqueter, commenter, prévenir le client par e-mail. Une exécution par événement, jamais de boucle, et 30 jours d’historique.',
			href: '/produit/module-automatisations/',
		},
		{
			title: 'Portail client',
			tag: '4.13',
			text: 'Un lien en lecture seule, sans compte : l’avancement, les jalons et les seules tâches que vous rendez visibles. Révocable à tout moment, avec une date d’expiration si vous voulez.',
			href: '/produit/module-portail-client/',
		},
		{
			title: 'Assistant Spart AI',
			tag: 'bêta',
			text: 'Résume une tâche, rédige une description, répond sur l’avancement d’un projet en citant ses tâches. Il dit quand il ne sait pas, et ne modifie rien sans votre validation.',
			href: '#spart-ai',
		},
		{
			title: 'Serveur MCP',
			tag: 'bêta',
			text: 'Connectez votre propre assistant IA : il lit vos projets et vos tâches, en crée et les met à jour, avec vos droits.',
			href: '/produit/module-api-webhooks-et-serveur-mcp/',
		},
		{
			title: 'Exports PDF et Markdown',
			tag: '4.12',
			text: 'Une tâche en PDF, avec ses sous-tâches et ses commentaires. Un projet entier en Markdown.',
			href: '/notes-de-version/notes-de-version-4-12/',
		},
		{
			title: 'Discord',
			tag: '4.11',
			text: 'Les notifications d’un projet arrivent dans le salon Discord de votre choix.',
			href: '/produit/module-integrations/',
		},
	],
};
// ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────

export const pricing = {
	title: 'Commencez gratuitement, payez au siège.',
	text: 'Un prix par siège et par mois. Un siège, c’est un membre de l’espace de travail.',
	plans: [
		{
			name: 'Gratuit',
			price: '0 €',
			unit: 'par siège et par mois',
			includes: ['Jusqu’à 10 sièges', 'API : 1 000 requêtes par jour'],
		},
		{
			name: 'Team',
			price: '9 €',
			unit: 'par siège et par mois',
			includes: ['Portail client', 'API : 10 000 requêtes par jour', 'Option API étendue'],
		},
		{
			name: 'Business',
			price: '19 €',
			unit: 'par siège et par mois',
			includes: [
				'Tout Team',
				'Jusqu’à 20 automatisations actives',
				'Assistant Spart AI (bêta)',
				'API : 50 000 requêtes par jour',
			],
		},
		{
			name: 'Enterprise',
			price: 'Sur devis',
			unit: 'contrat négocié',
			includes: [
				'Tout Business',
				'Automatisations sans limite',
				'SLA de disponibilité de 99,9 %',
				'Support dédié',
				'API : 200 000 requêtes par jour',
			],
		},
	] satisfies Plan[],
	footnote:
		'Option API étendue : 49 € par mois et par espace de travail, pour dépasser le quota journalier. Factures PDF dans l’administration de l’espace de travail.',
	href: '/produit/offres-et-tarifs/',
};

export const footer = {
	tagline: 'Le bon tempo pour vos projets.',
	links: [
		{ label: 'Wiki interne', href: wikiHref },
		{ label: 'Vision produit', href: '/vision-et-strategie/vision-produit/' },
		{ label: 'Notes de version', href: '/notes-de-version/notes-de-version-4-13/' },
		{ label: 'Offres et tarifs', href: '/produit/offres-et-tarifs/' },
	],
	fiction:
		'Cadenza est une entreprise imaginaire, créée pour la démonstration de René. Personnes, sociétés et chiffres sont inventés.',
};
