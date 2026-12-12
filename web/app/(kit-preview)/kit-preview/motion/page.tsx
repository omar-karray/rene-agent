import type { Metadata } from "next";
import { MotionLab } from "@/components/motion-lab/motion-lab";
// The port's motion CSS (unchanged) and the lab's own rules: imported here only, so only this route loads them.
import "@/components/motion-lab/rene-motion.css";
import "@/components/motion-lab/motion-lab.css";

export const metadata: Metadata = { title: "René's motion lab · kit preview", robots: { index: false } };

/**
 * René's motion lab (`/kit-preview/motion`), in English: every animation of the designer's final set (brand/motion/port)
 * in its real place (the sign-in, a new chat, René working and waiting, a card sent, the launcher, the docs home), with
 * a switcher per moment and the owner's picks as one line to copy. Temporary: after the pick, the chosen ids move into
 * `ReneMark` / `ReneHero` and this page goes.
 */
export default function Page() {
  return <MotionLab />;
}
