import { Suspense } from "react";
import { BenchNav, BenchNavFrame } from "@/components/bench/nav";
import { BenchTarget } from "./target";

/**
 * The bench (ADR-120): Sessions (`/console/bench`), Sets, a Session's chat view, Results. One target today, René:
 * his renderer draws what is his own (a turn's trace, his figures) on every bench page. The tabs read the path,
 * request data: they render inside a Suspense boundary, their frame drawn meanwhile.
 */
export default function BenchLayout({ children }: LayoutProps<"/console/bench">) {
  return (
    <BenchTarget>
      <div className="flex flex-col gap-5">
        <Suspense fallback={<BenchNavFrame active={null} />}>
          <BenchNav />
        </Suspense>
        {children}
      </div>
    </BenchTarget>
  );
}
