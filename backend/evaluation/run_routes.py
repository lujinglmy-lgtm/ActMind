from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from actmind.evaluation.runner import run_evaluation


def parse_args():
    parser = argparse.ArgumentParser(description="Run ActMind route evaluation")
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--provider", choices=["mock", "deepseek", "qwen"], required=True)
    parser.add_argument("--embedding-provider", choices=["mock", "aliyun"], required=True)
    parser.add_argument("--mode", choices=["probe", "cascade"], default="cascade")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--direct-threshold", type=float, default=0.82)
    parser.add_argument("--min-margin", type=float, default=0.08)
    parser.add_argument("--llm-min-confidence", type=float, default=0.65)
    return parser.parse_args()


async def main():
    args = parse_args()
    payload = await run_evaluation(
        dataset_path=args.dataset.resolve(),
        provider=args.provider,
        embedding_provider=args.embedding_provider,
        mode=args.mode,
        concurrency=args.concurrency,
        direct_threshold=args.direct_threshold,
        min_margin=args.min_margin,
        llm_min_confidence=args.llm_min_confidence,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload.get("metrics", payload["metadata"]), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
