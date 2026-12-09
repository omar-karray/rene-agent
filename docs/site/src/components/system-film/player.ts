// The system film's player: turns the scenes' declared cues (data-fx, data-at… see ./scenes.ts) into Web
// Animations, one animation per element spanning its whole chapter, so a chapter is a set of animations that
// start, pause and seek together. The current chapter's progress bar is the clock: when it finishes, the next
// chapter starts (and after the last, the first). A film of one chapter (on that chapter's page) fades out and
// plays again. The step subtitles and the step marker under the drawing carry the same cues and play with their
// chapter. Times are already on the real clock (./scenes.ts, ./timing.ts): the run travels eased into each node,
// then the step dwells while its subtitle is read, its highlight breathing and the marker's dot filling. No library.
//
// The landing's film (film="product") is one scene with no progress bar, subtitles or chapter buttons; an empty
// animation on its scene keeps its time. It does not fade out: it loops seamlessly from a loop point (`data-loop` on
// its scene, `loop()` below): its own last seconds clear the story away and leave exactly the frame of that point (the
// stack and the empty frames standing), and every animation jumps back there together. On a narrow screen (COMPACT)
// it shows its still, the whole system, and a button opens it in a full-viewport dialog where it plays (README.md,
// "The landing").
//
// A single chapter's restart (the docs pages): when a chapter ends, all its animations have finished and, with fill 'both', hold its final
// frame; the scene fades out over them, then everything is cancelled and rebuilt from the first frame while the
// scene is invisible. The finished animations are set aside (`held`) and never played again: Animation.play() on a
// finished animation rewinds it to its start (the Web Animations "auto-rewind"), which snapped the whole film back
// to its first, nearly empty frame at the start of the fade-out and replayed its opening under it.
//
// It plays only when the stage is on screen and the tab is visible; the Pause button stops it for good (WCAG
// 2.2.2). With `prefers-reduced-motion: reduce` nothing moves: a chapter is shown as its final frame, which is
// the markup itself, and the chapter buttons still switch chapters.

import { BREATH, FX_DUR as DUR, RESTART_FADE } from './timing';

const EASE = 'cubic-bezier(.25,.7,.25,1)';
const MOVE_EASE = 'cubic-bezier(.45,0,.2,1)'; // the run travels smoothly and eases out into the next node
const BREATHE_EASE = 'ease-in-out';
const BREATHE_LOW = 0.45; // a lit highlight's opacity at the bottom of a breath
const STATES: Record<string, [Keyframe, Keyframe]> = {
	rise: [{ opacity: 0, transform: 'translateY(14px)' }, { opacity: 1, transform: 'translateY(0)' }],
	fade: [{ opacity: 0 }, { opacity: 1 }],
	pop: [{ opacity: 0, transform: 'scale(.5)' }, { opacity: 1, transform: 'scale(1)' }],
	grow: [{ opacity: 0, transform: 'scaleX(0)' }, { opacity: 1, transform: 'scaleX(1)' }],
	draw: [{ strokeDashoffset: 1 }, { strokeDashoffset: 0 }],
	fill: [{ transform: 'scale(0)' }, { transform: 'scale(1)' }], // the step marker's dot, evenly over the dwell
	drop: [{ opacity: 0, transform: 'translateY(-30px)' }, { opacity: 1, transform: 'translateY(0)' }], // falls into place (the landing's stack)
};

const num = (v: string | undefined, d: number) => (v === undefined || v === '' ? d : Number(v));

/** Below this width the landing's film is too small to read while it moves: the frames' smallest text falls under
 * 7 px. 720 px sits under the narrowest tablet in portrait (744 px) and above every phone in portrait (≤ 430 px). */
const COMPACT = '(max-width: 719.98px)';

/** Keyframes for one element over a chapter of `len` seconds, offsets as fractions of the chapter. */
function frames(el: SVGElement | HTMLElement, len: number): Keyframe[] {
	const d = el.dataset;
	const fx = d.fx ?? 'fade';
	const at = num(d.at, 0);
	const off = (t: number) => Math.min(1, Math.max(0, t / len));
	const out: Keyframe[] = [];
	const push = (t: number, k: Keyframe) => {
		const offset = Math.max(off(t), out.length ? (out[out.length - 1].offset as number) : 0);
		out.push({ ...k, offset });
	};
	if (fx === 'move') {
		// "x,y@t x,y@t …": absolute times in the chapter.
		const steps = (d.path ?? '').split(' ').map((p) => {
			const [xy, t] = p.split('@');
			const [x, y] = xy.split(',');
			return { transform: `translate(${x}px,${y}px)`, t: Number(t) };
		});
		const first = steps[0];
		const last = steps[steps.length - 1];
		push(0, { opacity: 0, transform: first.transform });
		push(first.t - 0.05, { opacity: 0, transform: first.transform });
		steps.forEach((s) => push(s.t, { opacity: 1, transform: s.transform, easing: MOVE_EASE }));
		const end = d.stay ? 1 : 0;
		push(last.t + 0.15, { opacity: end, transform: last.transform });
		push(len, { opacity: end, transform: last.transform });
		return out;
	}
	const [from, to] = STATES[fx] ?? STATES.fade;
	const shown: Keyframe = d.to ? { ...to, opacity: Number(d.to) } : to;
	push(0, from);
	push(at, { ...from, easing: fx === 'fill' ? 'linear' : EASE });
	const settled = at + num(d.dur, DUR[fx] ?? 0.5);
	push(settled, d.breathe ? { ...shown, easing: BREATHE_EASE } : shown);
	if (d.breathe) {
		// A lit highlight breathes while its step is read: down and up again, one BREATH at a time, until it goes out.
		const until = d.out === undefined ? len : Number(d.out);
		for (let t = settled + BREATH / 2; t + BREATH / 2 <= until; t += BREATH) {
			push(t, { ...shown, opacity: BREATHE_LOW, easing: BREATHE_EASE });
			push(t + BREATH / 2, { ...shown, easing: BREATHE_EASE });
		}
	}
	if (d.out !== undefined) {
		const rest = { ...shown, opacity: num(d.rest, 0) };
		push(Number(d.out), shown);
		push(Number(d.out) + num(d.outdur, 0.35), rest);
		push(len, rest);
	} else push(len, shown);
	return out;
}

class Film {
	private scenes: SVGGElement[];
	private chapters: HTMLButtonElement[];
	private captions: HTMLElement[];
	private fills: HTMLElement[];
	private playBtn: HTMLButtonElement;
	private anims: Animation[] = [];
	private held: Animation[] = []; // finished, holding the final frame while it fades out: never played again
	private clock: Animation | null = null;
	private current = 0;
	private userPaused = false;
	private inView = false;
	private ended = false; // paused on a chapter's final frame after a chapter click
	private reduced: MediaQueryList;
	private compact: MediaQueryList | null = null; // the landing's film only: phones get the still and the dialog
	private dialog: HTMLDialogElement | null = null;

	constructor(private root: HTMLElement) {
		this.scenes = [...root.querySelectorAll<SVGGElement>('[data-scene]')];
		this.chapters = [...root.querySelectorAll<HTMLButtonElement>('[data-chapter]')];
		this.captions = [...root.querySelectorAll<HTMLElement>('[data-caption]')];
		this.fills = [...root.querySelectorAll<HTMLElement>('.sf-fill')];
		this.playBtn = root.querySelector<HTMLButtonElement>('[data-play]') as HTMLButtonElement;
		this.reduced = matchMedia('(prefers-reduced-motion: reduce)');

		this.playBtn.addEventListener('click', () => (this.userPaused ? this.play() : this.pause()));
		this.chapters.forEach((b, i) => b.addEventListener('click', () => this.choose(i)));
		this.reduced.addEventListener('change', () => this.show(this.current));
		const dialog = root.querySelector<HTMLDialogElement>('dialog[data-dialog]');
		if (dialog) this.mountDialog(dialog);
		document.addEventListener('visibilitychange', () => this.sync());
		new IntersectionObserver(
			([entry]) => {
				this.inView = entry.isIntersecting;
				this.sync();
			},
			{ threshold: 0.35 },
		).observe(root.querySelector('svg') as Element);
		this.show(0);
	}

	/** Shown as its final frame: reduced motion, or a phone outside the dialog. */
	private get still() {
		return this.reduced.matches || (!!this.compact?.matches && !this.dialog?.open);
	}

	/** The phone's way to the film: a button opens a modal dialog (Escape or its close button shut it; focus moves in
	 * and comes back; the page does not scroll behind it). The stage and the play button move into the dialog while
	 * it is open and back after; the film plays from its start there, and turns back into the still when it closes. */
	private mountDialog(dialog: HTMLDialogElement) {
		this.dialog = dialog;
		this.compact = matchMedia(COMPACT);
		const watch = this.root.querySelector<HTMLButtonElement>('[data-watch]') as HTMLButtonElement;
		const body = dialog.querySelector('[data-dialog-body]') as HTMLElement;
		const close = dialog.querySelector<HTMLButtonElement>('[data-close]') as HTMLButtonElement;
		const stage = this.root.querySelector('.sf-stage') as HTMLElement;
		const bar = this.root.querySelector('.sf-bar') as HTMLElement;
		const home = watch.closest('.sf-watch-row') as HTMLElement; // the stage and the bar sit just before it
		const layout = () => this.root.classList.toggle('is-compact', !!this.compact?.matches);
		watch.addEventListener('click', () => {
			this.userPaused = false; // opening it is asking to watch it
			body.append(stage, bar);
			document.documentElement.classList.add('sf-locked');
			dialog.showModal();
			close.focus();
			this.show(0);
		});
		close.addEventListener('click', () => dialog.close());
		dialog.addEventListener('close', () => {
			home.before(stage, bar);
			document.documentElement.classList.remove('sf-locked');
			this.show(0);
			// Back to the button that opened it; if the phone was turned meanwhile, that button is gone and the film
			// plays in the page: its play button then.
			(this.compact?.matches ? watch : this.playBtn).focus();
		});
		// Turning the phone while the dialog is open keeps it open (the viewer chose it); the page under it follows.
		this.compact.addEventListener('change', () => {
			layout();
			if (!dialog.open) this.show(0);
		});
		layout();
	}

	/** Shows chapter i from its start (or, without motion, as its final frame). */
	private show(i: number) {
		for (const a of [...this.held, ...this.anims]) a.cancel();
		this.clock?.cancel();
		this.held = [];
		this.anims = [];
		this.clock = null;
		this.current = i;
		this.ended = false;
		this.root.dataset.active = String(i);
		this.root.classList.toggle('is-anim', !this.still);
		this.root.classList.toggle('is-still', this.still);
		this.root.classList.toggle('is-reduced', this.reduced.matches);
		this.chapters.forEach((b, k) => {
			if (k === i) b.setAttribute('aria-current', 'step');
			else b.removeAttribute('aria-current');
			b.classList.toggle('is-done', k < i);
		});
		this.captions.forEach((c, k) => c.classList.toggle('is-current', k === i));
		if (this.still) return;
		const scene = this.scenes[i];
		const len = Number(scene.dataset.length);
		const opts: KeyframeAnimationOptions = { duration: len * 1000, fill: 'both' };
		const band = this.root.querySelectorAll<HTMLElement>(`[data-for-scene="${i}"] [data-fx]`); // subtitles, marker
		for (const el of [scene, ...scene.querySelectorAll<SVGElement>('[data-fx]'), ...band])
			this.anims.push(el.animate(frames(el, len), opts));
		const fill = this.fills[i]; // the landing's film has no progress bar: an empty animation keeps its time
		this.clock = fill ? fill.animate([{ transform: 'scaleX(0)' }, { transform: 'scaleX(1)' }], opts) : scene.animate([], opts);
		const loop = scene.dataset.loop; // the landing's film: its loop point
		this.clock.onfinish = () =>
			this.scenes.length > 1 ? this.show((i + 1) % this.scenes.length) : loop ? this.loop(Number(loop)) : this.restart();
		this.sync();
	}

	/** A film with a loop point (the landing's, `data-loop`): its last frame is drawn to be the frame at that point,
	 * so every animation, all finished on that frame, jumps back to it together and plays on. Nothing fades, nothing
	 * is rebuilt, and the jump shows nothing: the two frames are the same. Setting the time first means play() resumes
	 * from there (a finished animation only rewinds to its start when play() finds it at its end). */
	private loop(at: number) {
		this.all((a) => (a.currentTime = at * 1000));
		this.sync();
	}

	/** A single chapter: its final frame fades out (a short pause), then it plays again from its first frame. */
	private restart() {
		// The chapter's animations (and its full progress bar) have finished: they hold the final frame, which is what
		// fades out. Set aside, never played again (play() would rewind them: see the top of this file); show()
		// cancels them once the scene is invisible and rebuilds every animation from the first frame.
		this.held = this.clock ? [...this.anims, this.clock] : this.anims;
		const out: KeyframeAnimationOptions = { duration: RESTART_FADE * 1000, fill: 'forwards' };
		const fade = this.scenes[0].animate([{ opacity: 1 }, { opacity: 0 }], out);
		const bands = [...this.root.querySelectorAll<HTMLElement>('[data-for-scene="0"]')]; // subtitles, marker
		this.anims = bands.map((band) => band.animate([{ opacity: 1 }, { opacity: 0 }], out));
		this.clock = fade;
		fade.onfinish = () => this.show(0);
		this.sync();
	}

	private all(f: (a: Animation) => void) {
		this.anims.forEach(f);
		if (this.clock) f(this.clock);
	}

	/** Plays when nothing holds it: the user's pause, the stage off screen, a hidden tab, reduced motion. */
	private sync() {
		const go = !this.userPaused && this.inView && !document.hidden && !this.still;
		this.all((a) => (go ? a.play() : a.pause()));
		const paused = this.userPaused;
		this.playBtn.setAttribute('aria-label', this.root.dataset[paused ? 'playLabel' : 'pauseLabel'] as string);
		this.root.classList.toggle('is-paused', paused);
	}

	play() {
		this.userPaused = false;
		if (this.ended) this.all((a) => (a.currentTime = 0));
		this.ended = false;
		this.sync();
	}

	pause() {
		this.userPaused = true;
		this.sync();
	}

	/** A chapter click: playing, it plays from its start; paused, it shows the chapter's final frame. */
	private choose(i: number) {
		this.show(i);
		if (this.userPaused && !this.still) {
			const end = Number(this.scenes[i].dataset.length) * 1000 - 1;
			this.all((a) => (a.currentTime = end));
			this.ended = true;
		}
	}
}

export function mountFilms() {
	document.querySelectorAll<HTMLElement>('[data-system-film]').forEach((root) => {
		if (!root.dataset.ready) {
			root.dataset.ready = '1';
			new Film(root);
		}
	});
}
