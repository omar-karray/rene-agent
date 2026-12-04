import Link from "next/link";
import { FileText } from "lucide-react";
import { cn } from "@/lib/utils";
import { promptHref } from "../_lib/api";

/**
 * A prompt file's name, linking to its page in the console (`/console/prompts?name=…`). Neutral: we write the prompts;
 * only what the model wrote is violet.
 */
export function PromptLink({ name, className }: { name: string; className?: string }) {
  return (
    <Link
      href={promptHref(name)}
      title={`Open the prompt ${name}`}
      className={cn(
        "inline-flex h-5 shrink-0 items-center gap-1 rounded border bg-background px-1.5 font-mono text-[11px] leading-none whitespace-nowrap text-muted-foreground transition-colors outline-none hover:bg-muted hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring",
        className,
      )}
    >
      <FileText className="size-3" aria-hidden />
      {name}
    </Link>
  );
}
