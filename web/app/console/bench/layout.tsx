import { BenchTarget } from "./target";

/**
 * The bench (ADR-120): one page, `/console/bench`, the old workbench's (the sets' card, the workbench, Results as a
 * tab). One target today, René: his renderer draws what is his own (his thread, an answer's trace, his figures).
 */
export default function BenchLayout({ children }: LayoutProps<"/console/bench">) {
  return <BenchTarget>{children}</BenchTarget>;
}
