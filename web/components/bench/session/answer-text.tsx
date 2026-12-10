/**
 * An answer as the app's chat shows it: the model's Markdown, in the AI violet's margin, in its own language. Defused
 * as the product's chat does it: no HTML, no images (their alt text stays), no link (its words stay as plain text).
 * The product's own renderer draws each ref as a chip from the product's data; the bench reads any target's answer,
 * so it keeps the words the model wrote.
 */
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import type { ReactNode } from "react";

const COMPONENTS: Components = {
  a: ({ children }: { children?: ReactNode }) => <span className="font-medium">{children}</span>,
  img: ({ alt }: { alt?: string }) => <>{alt ?? ""}</>,
};

export function AnswerText({ text }: { text: string }) {
  return (
    <div lang="fr" className="md border-l-2 border-ai/40 pl-3 text-sm">
      <ReactMarkdown remarkPlugins={[remarkGfm]} urlTransform={() => ""} skipHtml components={COMPONENTS}>
        {text}
      </ReactMarkdown>
    </div>
  );
}
