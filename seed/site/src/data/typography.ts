// French typesetting for the product page copy: a no-break space before « : » € % » and after « « », a narrow one
// before « ; ? ! » and between thousands (« 2 000 »), so a line never starts with a colon or splits a number. Applied
// once to the whole data module (src/pages/index.astro), so the copy in src/data/landing.ts stays plain to edit.

const NBSP = ' ';
const NNBSP = ' ';

export function frenchSpacing(text: string): string {
	return text
		.replace(/ ([:»€%])/g, `${NBSP}$1`)
		.replace(/ ([;?!])/g, `${NNBSP}$1`)
		.replace(/« /g, `«${NBSP}`)
		.replace(/(\d) (?=\d{3}\b)/g, `$1${NNBSP}`);
}

/** Every string of `value`, at any depth, through frenchSpacing (hrefs and ids hold no spaces: left unchanged). */
export function typeset<T>(value: T): T {
	if (typeof value === 'string') return frenchSpacing(value) as T;
	if (Array.isArray(value)) return value.map(typeset) as T;
	if (value && typeof value === 'object') {
		return Object.fromEntries(Object.entries(value).map(([key, item]) => [key, typeset(item)])) as T;
	}
	return value;
}
