import { Badge } from "@/components/ui/badge";
import type { Dictionary } from "@/lib/i18n/fr";

/** A request's title opening its side panel, in a list that names it without the model's spark. */
export const TITLE_LINK =
  "rounded font-medium underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50";

/** « signal isolé »: a request no theme carries, its reason in the tooltip. */
export function IsolatedTag({ t }: { t: Dictionary }) {
  return (
    <Badge variant="outline" title={t.ranking.isolatedHint} className="font-normal text-muted-foreground">
      {t.ranking.isolated}
    </Badge>
  );
}
