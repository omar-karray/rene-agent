/** The console kit's charts' own words (English, ADR-025): the view switch and what an absent value says. */
export const CHART = {
  view: { chart: "chart", table: "table" },
  viewOf: (title: string) => `${title}: view`,
  absent: "no value",
} as const;
