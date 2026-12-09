"""`python -m app.seedgen`: one generation from the command line (the console's dataset generator, no review).

    uv run python -m app.seedgen --count 5 --seed 7 --injections 1 --new-share 0.4 --out /tmp/batches

Writes the batch to `--out` (default: `seed/generated/`) and prints where, what was dropped and the tokens.
Needs `MISTRAL_API_KEY` in the environment; reads the canon from the repository; never reads the database.
"""

import argparse
import asyncio
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

from app.core.llm import LLMClient, LLMError
from app.core.settings import get_settings
from app.domain.vocabulary import Channel, FeedbackKind
from app.seedgen.batch import list_batches, new_batch_id
from app.seedgen.canon import Canon
from app.seedgen.graph import Node, generate, prepare
from app.seedgen.plan import GenerateSettings
from app.seedgen.routes import GENERATED, cloud_config


class Printer:
    def step(self, node: Node, done: int, total: int) -> None:
        if done == total:
            print(f"  {node}: {done}/{total}", file=sys.stderr)


def _mix(text: str | None) -> dict[str, int] | None:
    if not text:
        return None
    return {k: int(v) for k, v in (pair.split("=") for pair in text.split(","))}


async def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.seedgen")
    parser.add_argument("--count", type=int, default=5)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--injections", type=int, default=0)
    parser.add_argument("--new-share", type=float, default=0.3)
    parser.add_argument("--window", type=int, default=14)
    parser.add_argument("--modules", default="", help="comma-separated module ids (product.yaml)")
    parser.add_argument("--channels", default=None, help="weights, e.g. email=2,intake=1")
    parser.add_argument("--kinds", default=None, help="weights, e.g. bug=1,feature_request=2")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    repo = get_settings().repo_dir
    out = args.out or repo / GENERATED
    settings = GenerateSettings(
        count=args.count,
        seed=args.seed,
        injections=args.injections,
        new_company_share=args.new_share,
        window_days=args.window,
        modules=[m for m in args.modules.split(",") if m],
        channels=cast(dict[Channel, int] | None, _mix(args.channels)),
        kinds=cast(dict[FeedbackKind, int] | None, _mix(args.kinds)),
    )
    config = cloud_config()
    if not config.configured:
        print("MISTRAL_API_KEY is not set: nothing was sent", file=sys.stderr)
        return 2
    created_at = datetime.now(UTC)
    taken = [b.tag for b in list_batches(out)] if out.is_dir() else []
    batch_id, tag = new_batch_id(created_at, settings.seed, taken)
    context = prepare(
        llm_for=lambda guard: LLMClient(config, redactor=guard),
        canon=Canon.load(repo),
        repo_dir=repo,
        out_dir=out,
        batch_id=batch_id,
        tag=tag,
        created_at=created_at,
        progress=Printer(),
    )
    try:
        batch = await generate(settings, context)
    except LLMError as e:
        print(f"FAILED: {e}", file=sys.stderr)
        return 1
    print(f"{out / batch.batch}.yaml: {len(batch.items)} items, {len(batch.accounts)} new accounts")
    for dropped in batch.dropped:
        print(f"  dropped {dropped.id} ({dropped.channel}, {dropped.kind}): {'; '.join(dropped.reasons)}")
    usage = batch.usage
    print(
        f"{batch.model}: {usage.calls} calls, {usage.input_tokens} input + {usage.output_tokens} output"
        f" tokens, {batch.seconds} s"
    )
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
