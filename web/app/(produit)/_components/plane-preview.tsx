"use client";

import { createElement, useMemo, type ReactNode } from "react";
import { Fold } from "@/components/kit/panel/fold";
import type { Dictionary } from "@/lib/i18n/fr";
import type { PlanePreview as Preview } from "@/lib/product";
import { BacklogKey } from "./backlog-key";
import { ReviewSection } from "./review-parts";
import { Num } from "./text";

/*
 * « Aperçu Plane » (review §8.6; a bug sheet's too, without a parent): exactly what Plane will receive when the PO
 * approves, before « Valider et envoyer dans Plane »: the title, the labels, the priority, the parent work item, the
 * external id, and the description as code built it (`stories/delivery/render.py`). The description is HTML the API
 * escaped; it is still shown through an allow-list of plain tags, never as raw HTML: anything else keeps its text and
 * loses its tag.
 */

const ALLOWED = new Set(["p", "h3", "h4", "ul", "ol", "li", "em", "strong", "b", "i", "br", "code", "a"]);
const SAFE_HREF = /^(https?:\/\/|\/)/i;

function toReact(node: Node, key: number): ReactNode {
  if (node.nodeType === Node.TEXT_NODE) return node.textContent;
  if (node.nodeType !== Node.ELEMENT_NODE) return null;
  const element = node as Element;
  const children = Array.from(element.childNodes).map((child, i) => toReact(child, i));
  const tag = element.tagName.toLowerCase();
  if (!ALLOWED.has(tag)) return createElement("span", { key }, ...children);
  if (tag === "a") {
    const href = element.getAttribute("href") ?? "";
    return SAFE_HREF.test(href)
      ? createElement("a", { key, href, target: "_blank", rel: "noreferrer", className: "underline underline-offset-2" }, ...children)
      : createElement("span", { key }, ...children);
  }
  return createElement(tag, { key }, ...children);
}

function SafeHtml({ html }: { html: string }) {
  const nodes = useMemo(() => {
    if (typeof DOMParser === "undefined") return null;
    const body = new DOMParser().parseFromString(html, "text/html").body;
    return Array.from(body.childNodes).map((child, i) => toReact(child, i));
  }, [html]);
  return <>{nodes}</>;
}

/** The description's lines as Plane shows them (its paragraphs, list items and headings), for the fold's summary. */
export function descriptionLines(html: string): number {
  return (html.match(/<(p|li|h3|h4)\b/gi) ?? []).length;
}

/**
 * The preview, compact (design-2/stories/spec.md, board 3, 9): the fields on a few lines, the description folded with
 * its size in words (`descriptionMeta`, the caller's: a story says no customer quote leaves, a sheet what it holds).
 */
export function PlanePreviewCard({
  id,
  preview,
  descriptionMeta,
  t,
}: {
  id: string;
  preview: Preview;
  descriptionMeta: string;
  t: Dictionary;
}) {
  const p = t.stories.plane;
  return (
    <ReviewSection id={id} title={t.stories.sections.plane} meta={t.stories.sections.planeMeta}>
      <div className="flex flex-col gap-3 rounded-lg border p-3">
        <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-1.5 text-sm">
          <dt className="text-muted-foreground">{p.name}</dt>
          <dd className="font-medium" lang="fr">
            {preview.name}
          </dd>
          <dt className="text-muted-foreground">{p.labels}</dt>
          <dd className="flex flex-wrap gap-1">
            {preview.labels.map((label) => (
              <span key={label} className="rounded border bg-muted/40 px-1.5 font-mono text-xs">
                {label}
              </span>
            ))}
          </dd>
          <dt className="text-muted-foreground">{p.priority}</dt>
          <dd>{p.priorities[preview.priority] ?? preview.priority}</dd>
          {preview.parent_ref && (
            <>
              <dt className="text-muted-foreground">{p.parent}</dt>
              <dd className="flex flex-col">
                <BacklogKey refText={preview.parent_ref} />
                <span className="text-xs text-muted-foreground">{p.parentHint(preview.parent_ref)}</span>
              </dd>
            </>
          )}
          <dt className="text-muted-foreground">{p.externalId}</dt>
          <dd>
            <Num className="text-xs">{preview.external_id}</Num>
          </dd>
        </dl>
        <Fold label={p.description} summary={descriptionMeta}>
          <div
            lang="fr"
            className="max-h-96 overflow-auto rounded-md border bg-muted/20 p-3 text-sm [&_h3]:mt-3 [&_h3]:font-semibold [&_li]:ml-4 [&_li]:list-disc [&_p]:my-1.5"
          >
            <SafeHtml html={preview.description_html} />
          </div>
        </Fold>
      </div>
    </ReviewSection>
  );
}
