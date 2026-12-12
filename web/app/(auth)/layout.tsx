import type { ReactNode } from "react";
import { LocaleSync } from "@/components/locale";

/**
 * René's sign-in, outside the product shell (no top bar, no René window, no query client: its one call is the form's
 * `POST /api/auth/sign-in`, lib/auth.ts, from the browser; the gate's `?rd=` is the way back it passes on). The
 * locale and the theme are the product's: French by default, dark by default, each the stored choice before first
 * paint (the root layout's boot scripts, lib/i18n/locale.ts and lib/theme.ts; `ThemeSync` keeps the theme in step).
 * `product-shell` hides it while the stored locale is not rendered yet, as on every product screen (globals.css).
 */
export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <>
      <LocaleSync />
      <div className="product-shell flex min-h-full flex-1 flex-col">{children}</div>
    </>
  );
}
