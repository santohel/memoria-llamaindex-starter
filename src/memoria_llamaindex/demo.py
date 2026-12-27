"""Cross-run demo: save in one process, recall in a fresh one.

Each subcommand is a separate process with no shared local state, which is
the point: anything the second process recalls came from Memoria, not
from a file or an in-memory cache.

    export MEMORIA_API_KEY=mem_...
    python -m memoria_llamaindex.demo save
    python -m memoria_llamaindex.demo recall
    python -m memoria_llamaindex.demo receipt --memory-id mem-...
"""

from __future__ import annotations

import argparse
import json
import sys

from .client import MemoriaClient, MemoriaError

DEMO_NOTE = (
    "Decision: the staging deploy freeze starts Friday 16:00 UTC, "
    "and the release manager is Priya."
)
DEMO_REASON = "Agreed in the release planning session; saved by the LlamaIndex starter demo."
DEMO_TOPIC = "demo/release-planning"
DEMO_QUERY = "When does the staging deploy freeze start, and who is the release manager?"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    save = sub.add_parser("save", help="Save the demo memory (session 1)")
    save.add_argument("--note", default=DEMO_NOTE)
    save.add_argument("--reason", default=DEMO_REASON)
    save.add_argument("--topic", default=DEMO_TOPIC)

    recall = sub.add_parser("recall", help="Recall it in a fresh process (session 2)")
    recall.add_argument("--query", default=DEMO_QUERY)

    receipt = sub.add_parser("receipt", help="Fetch a memory receipt as JSON")
    receipt.add_argument("--memory-id", required=True)
    receipt.add_argument("--out", default="receipt.json")

    args = parser.parse_args(argv)

    try:
        client = MemoriaClient.from_env()
        if args.command == "save":
            result = client.save_memory(note=args.note, reason=args.reason, topic=args.topic, confidence="high")
        elif args.command == "recall":
            result = client.find_memory(query=args.query)
        else:
            result = client.get_receipt(memory_id=args.memory_id)
            with open(args.out, "w", encoding="utf-8") as handle:
                json.dump(result, handle, indent=2)
            print(f"Receipt written to {args.out}")
            print(f"Verify it with: npx memoria-agent receipt verify {args.out}")
    except MemoriaError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(result, indent=2, sort_keys=True) if not isinstance(result, str) else result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
