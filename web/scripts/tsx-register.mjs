/** `node --import ./scripts/tsx-register.mjs`: the hooks of `tsx-hooks.mjs`, for the render checks of `.tsx` views. */
import { register } from "node:module";

register("./tsx-hooks.mjs", import.meta.url);
