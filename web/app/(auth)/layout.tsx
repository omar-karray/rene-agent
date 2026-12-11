import type { ReactNode } from "react";
import { FollowSystemTheme } from "@/components/auth/system-theme";
import { systemThemeScript } from "@/components/auth/system-theme-script";
import { LocaleSync } from "@/components/locale";

/**
 * René's sign-in, outside the product shell (no top bar, no René window, no query client: it calls no API). The
 * locale is the product's (French by default, the stored choice before first paint); the theme is the system's
 * until the person has chosen one (components/auth/system-theme.tsx). `product-shell` hides it while the stored locale
 * is not rendered yet, as on every product screen (globals.css).
 */
export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <>
      <script dangerouslySetInnerHTML={{ __html: systemThemeScript() }} />
      <LocaleSync />
      <FollowSystemTheme />
      <div className="product-shell flex min-h-full flex-1 flex-col">{children}</div>
    </>
  );
}
