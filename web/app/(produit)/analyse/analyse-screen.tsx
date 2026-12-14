"use client";

import { useState } from "react";
import { useLocale } from "@/components/locale";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { DICTIONARIES } from "@/lib/i18n/locale";
import { useRequests, useThemes } from "../_components/catalog";
import { DoneLine, DoneScope } from "../_components/edit/done";
import { CreateTheme } from "../_components/edit/theme-edit";
import { Num, PageHeader } from "../_components/text";
import { OnUrlParam, replaceUrlParam } from "../_components/url-param";
import { AnalysisRunPanel, useAnalysisRun } from "./analysis-run";
import { OutsideThemes } from "./outside-themes";
import { ThemesBody } from "./theme-list";

/** The page's two views, in `?tab=`: the themes by default (no parameter), what formed no theme apart. */
type View = "themes" | "hors-theme";
const viewOf = (value: string | null): View => (value === "hors-theme" ? "hors-theme" : "themes");

/**
 * Analyse (/analyse, TU.7: « what did René understand? »; the Thèmes page before). Two tabs, the choice in the
 * address: « Thèmes » (theme-list.tsx: one card per theme) and « Hors thème » (outside-themes.tsx: the requests born
 * outside any theme, as cards or as a list). An analysis running when the page opens shows its live run
 * panel under the header (TU.10: the simulator's button left the header). Both tabs stay mounted. The header's one
 * action, « Nouveau thème » (R5), opens the new theme in the side panel; its « C'est fait » line shows under the header.
 */
export function AnalyseScreen() {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const analysis = useAnalysisRun();
  const [view, setView] = useState<View>("themes");
  const themes = useThemes();
  const requests = useRequests();
  const outside = requests.data?.filter((f) => f.theme_id === null).length;

  const show = (next: View) => {
    setView(next);
    replaceUrlParam("tab", next === "themes" ? null : next);
  };

  return (
    <DoneScope>
      <div className="flex flex-col gap-6">
        <OnUrlParam name="tab" onValue={(value) => setView(viewOf(value))} />
        {/* « Nouveau thème » (R5): the one edit outside a panel, there is no theme to open yet. */}
        <PageHeader title={t.screens.analyse.title} subtitle={t.screens.analyse.subtitle} actions={<CreateTheme />} />
        <DoneLine className="max-w-2xl" />
        <AnalysisRunPanel analysis={analysis} locale={locale} t={t} />
        <Tabs value={view} onValueChange={(value) => show(viewOf(value))} className="gap-6">
          <TabsList variant="line" aria-label={t.analyse.tabs.label}>
            <TabsTrigger value="themes">
              {t.analyse.tabs.themes}
              {themes.data && <Num className="text-xs text-muted-foreground">{themes.data.length}</Num>}
            </TabsTrigger>
            <TabsTrigger value="hors-theme">
              {t.analyse.tabs.outside}
              {outside !== undefined && <Num className="text-xs text-muted-foreground">{outside}</Num>}
            </TabsTrigger>
          </TabsList>
          <TabsContent value="themes" forceMount className="data-[state=inactive]:hidden">
            <ThemesBody t={t} fresh={analysis.fresh} onOutside={() => show("hors-theme")} />
          </TabsContent>
          <TabsContent value="hors-theme" forceMount className="flex flex-col gap-8 data-[state=inactive]:hidden">
            <OutsideThemes t={t} />
          </TabsContent>
        </Tabs>
      </div>
    </DoneScope>
  );
}
