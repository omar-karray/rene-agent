"use client";

import type { ReactNode } from "react";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { cn } from "@/lib/utils";

/** Heading anchor ids, shared with the table of contents. */
export function slugify(text: string): string {
  return text
    .toLowerCase()
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/(^-|-$)/g, "");
}

function textOf(node: ReactNode): string {
  if (typeof node === "string" || typeof node === "number") return String(node);
  if (Array.isArray(node)) return node.map(textOf).join("");
  if (node && typeof node === "object" && "props" in node) {
    return textOf((node as { props: { children?: ReactNode } }).props.children);
  }
  return "";
}

type HeadingProps = { children?: ReactNode };
const H1 = ({ children }: HeadingProps) => <h1 id={slugify(textOf(children))}>{children}</h1>;
const H2 = ({ children }: HeadingProps) => <h2 id={slugify(textOf(children))}>{children}</h2>;
const H3 = ({ children }: HeadingProps) => <h3 id={slugify(textOf(children))}>{children}</h3>;
const H4 = ({ children }: HeadingProps) => <h4 id={slugify(textOf(children))}>{children}</h4>;

const blockComponents: Components = { h1: H1, h2: H2, h3: H3, h4: H4 };
const inlineComponents: Components = { p: ({ children }) => <>{children}</> };

/** GitHub-flavoured Markdown (tables, strikethrough), styled by `.md` in globals.css. */
export function Markdown({ text, inline = false, className }: { text: string; inline?: boolean; className?: string }) {
  if (inline) {
    return (
      <span className={cn("md-inline", className)}>
        <ReactMarkdown remarkPlugins={[remarkGfm]} components={inlineComponents}>
          {text}
        </ReactMarkdown>
      </span>
    );
  }
  return (
    <div className={cn("md", className)}>
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={blockComponents}>
        {text}
      </ReactMarkdown>
    </div>
  );
}
