"use client";

import { ChevronDown, Search } from "lucide-react";
import { useId, type ComponentProps, type ReactNode } from "react";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

/*
 * The console kit's one field style (owner, 2026-12-11: « the inputs' hover and focus are not good, we need épuré »):
 * a calm border, a clear hover, a visible focus ring for the keyboard, an error state with its message under the
 * field; labels above, hints muted below. Checkbox and radio rows are whole-row targets with a hover background.
 */

/** A text field, a select, a textarea: the same border, hover, focus and error. */
export const INPUT =
  "h-8 rounded-lg border border-input bg-background px-2.5 text-sm shadow-none transition-[border-color,box-shadow] outline-none md:text-sm hover:border-ring/50 focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/25 aria-invalid:border-bad/50 aria-invalid:ring-0 aria-invalid:focus-visible:ring-2 aria-invalid:focus-visible:ring-bad/15 disabled:opacity-50 dark:bg-input/20 dark:aria-invalid:border-bad/60 dark:aria-invalid:ring-0";

/**
 * A select in the field style: a native `<select>` (the keyboard, the screen reader and the phone's own list stay
 * native) drawn without the browser's arrow, the kit's chevron at its right instead. `compact` is the toolbars' size
 * (h-7, text-xs). `className` sizes the box (a width, a max width); the select fills it.
 */
export function Select({
  size = "default",
  className,
  children,
  ...props
}: Omit<ComponentProps<"select">, "size"> & { size?: "default" | "compact" }) {
  const compact = size === "compact";
  return (
    <span className={cn("relative inline-flex min-w-0", className)} data-select={size}>
      <select
        {...props}
        className={cn(
          INPUT,
          "peer w-full cursor-pointer appearance-none",
          compact ? "h-7 pr-7 pl-2.5 text-xs md:text-xs" : "pr-8 pl-3",
        )}
      >
        {children}
      </select>
      <ChevronDown
        aria-hidden
        className={cn(
          "pointer-events-none absolute top-1/2 right-1.5 -translate-y-1/2 text-foreground peer-disabled:opacity-50",
          compact ? "size-3.5" : "size-4",
        )}
      />
    </span>
  );
}

/** A textarea in the same style (its height grows with its text). */
export const TEXTAREA = cn(INPUT, "h-auto min-h-20 py-2 font-mono text-xs md:text-xs");

/** What a field hands its control: its id, the note that describes it, whether it is wrong. */
export type FieldControl = { id: string; "aria-describedby"?: string; "aria-invalid"?: boolean };

/** A labelled field: the label above (a control may sit at its right), the control, then its error (red) or hint (muted). */
export function Field({
  label,
  aside,
  hint,
  error,
  className,
  children,
}: {
  label: string;
  /** A control on the label's row, at its right (the key's mode beside « Key »). */
  aside?: ReactNode;
  hint?: ReactNode;
  /** What is wrong with what was typed; shown instead of the hint. */
  error?: string | null;
  className?: string;
  children: (control: FieldControl) => ReactNode;
}) {
  const id = useId();
  const noteId = `${id}-note`;
  const note = error || hint;
  return (
    <div className={cn("flex min-w-0 flex-col gap-1.5", className)} data-field>
      {aside ? (
        <div className="flex items-center justify-between gap-3">
          <label htmlFor={id} className="text-xs font-medium text-foreground">
            {label}
          </label>
          {aside}
        </div>
      ) : (
        <label htmlFor={id} className="text-xs font-medium text-foreground">
          {label}
        </label>
      )}
      {children({ id, "aria-describedby": note ? noteId : undefined, "aria-invalid": error ? true : undefined })}
      {error ? (
        <p id={noteId} className="text-xs text-bad">
          {error}
        </p>
      ) : hint ? (
        <p id={noteId} className="text-xs text-muted-foreground">
          {hint}
        </p>
      ) : null}
    </div>
  );
}

/** A group of choices (checkbox rows, a segmented choice) under one label, with its hint below. */
export function FieldSet({ label, hint, className, children }: { label: string; hint?: ReactNode; className?: string; children: ReactNode }) {
  return (
    <fieldset className={cn("flex min-w-0 flex-col gap-1.5", className)}>
      <legend className="mb-1.5 text-xs font-medium text-foreground">{label}</legend>
      {children}
      {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
    </fieldset>
  );
}

const ROW =
  "flex w-full items-center gap-3 rounded-md px-2.5 py-2 text-left text-sm transition-colors outline-none has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-ring/25 focus-visible:ring-2 focus-visible:ring-ring/25";

/** A checkbox row: the whole row ticks, hovers and shows the keyboard focus; greyed when it cannot change. */
export function CheckRow({
  checked,
  disabled = false,
  onChange,
  aside,
  className,
  children,
  ...data
}: {
  checked: boolean;
  disabled?: boolean;
  onChange: () => void;
  /** What sits at the row's right end (a mark: « in the catalog »). */
  aside?: ReactNode;
  className?: string;
  children: ReactNode;
} & { [key: `data-${string}`]: string | boolean | undefined }) {
  return (
    <label
      {...data}
      className={cn(ROW, disabled ? "cursor-default text-muted-foreground" : "cursor-pointer hover:bg-muted/70", className)}
    >
      <input type="checkbox" className="size-3.5 shrink-0 accent-foreground" checked={checked} disabled={disabled} onChange={onChange} />
      <span className="min-w-0 flex-1">{children}</span>
      {aside}
    </label>
  );
}

/** A radio row: the whole row is the button; its dot filled when chosen, greyed with no hover when it cannot be. */
export function RadioRow({
  selected,
  disabled = false,
  onSelect,
  className,
  children,
  ...props
}: Omit<ComponentProps<"button">, "onSelect"> & { selected: boolean; disabled?: boolean; onSelect: () => void }) {
  return (
    <button
      type="button"
      role="radio"
      aria-checked={selected}
      aria-disabled={disabled || undefined}
      disabled={disabled}
      onClick={onSelect}
      className={cn(
        ROW,
        "items-start",
        selected ? "bg-muted" : !disabled && "hover:bg-muted/70",
        disabled && "cursor-not-allowed text-muted-foreground",
        className,
      )}
      {...props}
    >
      <span
        className={cn(
          "mt-[3px] size-3.5 shrink-0 rounded-full border",
          selected ? "border-[4px] border-foreground" : "border-muted-foreground/50",
        )}
        aria-hidden
      />
      <span className="flex min-w-0 flex-1 flex-col gap-0.5">{children}</span>
    </button>
  );
}

/** A form's section: its title as an overline, a control at its right if any, then its fields. */
export function FormSection({
  title,
  aside,
  className,
  children,
}: {
  title: string;
  aside?: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  const id = useId();
  return (
    <section aria-labelledby={id} className={cn("space-y-3.5", className)}>
      <div className="flex items-center justify-between gap-3">
        <h3 id={id} className="text-[11px] font-medium tracking-wide text-muted-foreground uppercase">
          {title}
        </h3>
        {aside}
      </div>
      {children}
    </section>
  );
}

/** A few options side by side, one chosen (a key's mode, a privacy). */
export function Segmented<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T;
  options: readonly { value: T; label: string }[];
  onChange: (value: T) => void;
}) {
  return (
    <div className="inline-flex w-fit shrink-0 rounded-lg border p-0.5" role="radiogroup" aria-label={label}>
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={o.value === value}
          onClick={() => onChange(o.value)}
          className={cn(
            "h-7 rounded-md px-3 text-sm transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/25",
            o.value === value ? "bg-muted font-medium text-foreground" : "text-muted-foreground hover:text-foreground",
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

/** Radio cards side by side (two per row from `sm`): one choice among a few, each with its name and one line. */
export function RadioCards({ label, className, children }: { label: string; className?: string; children: ReactNode }) {
  return (
    <div role="radiogroup" aria-label={label} className={cn("grid gap-2 sm:grid-cols-2", className)}>
      {children}
    </div>
  );
}

/** A radio card: the whole card is the button; a dot (filled when chosen), its name, one muted line under it. */
export function RadioCard({
  selected,
  disabled = false,
  onSelect,
  name,
  line,
  className,
  ...props
}: Omit<ComponentProps<"button">, "onSelect" | "name"> & {
  selected: boolean;
  disabled?: boolean;
  onSelect: () => void;
  name: string;
  line: string;
}) {
  return (
    <button
      type="button"
      role="radio"
      aria-checked={selected}
      disabled={disabled}
      onClick={onSelect}
      className={cn(
        "flex items-start gap-2.5 rounded-lg border px-3 py-2 text-left transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/25",
        selected ? "border-foreground/50 bg-muted" : !disabled && "hover:border-ring/50 hover:bg-muted/50",
        disabled && "cursor-not-allowed opacity-50",
        className,
      )}
      {...props}
    >
      <span
        className={cn(
          "mt-[3px] size-3.5 shrink-0 rounded-full border",
          selected ? "border-[4px] border-foreground" : "border-muted-foreground/50",
        )}
        aria-hidden
      />
      <span className="flex min-w-0 flex-col gap-0.5">
        <span className="text-sm font-medium">{name}</span>
        <span className="text-xs text-muted-foreground">{line}</span>
      </span>
    </button>
  );
}

/** A search box: an icon, the field; `autoFocus` marks it as the modal's first focus. */
export function SearchField({
  value,
  onChange,
  label,
  autoFocus = false,
  className,
}: {
  value: string;
  onChange: (value: string) => void;
  label: string;
  autoFocus?: boolean;
  className?: string;
}) {
  return (
    <div className={cn("relative min-w-0", className)}>
      <Search className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-muted-foreground" aria-hidden />
      <Input
        type="search"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={label}
        aria-label={label}
        data-autofocus={autoFocus || undefined}
        className={cn(INPUT, "w-full pl-8")}
      />
    </div>
  );
}
