"""CLI: python -m engine cases/atropine_01.json [--reveal] [--kb kb]
Печатает ответ движка в JSON. / Prints the engine response as JSON.
"""

import argparse
import json
import sys

from engine.diagnose import diagnose
from engine.loader import load_case, load_kb, reveal_hidden


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m engine")
    parser.add_argument("case", help="path to case JSON")
    parser.add_argument("--kb", default="kb", help="KB folder")
    parser.add_argument("--reveal", action="store_true", help="reveal hidden_findings")
    args = parser.parse_args(argv)

    case = load_case(args.case)
    if args.reveal:
        case = reveal_hidden(case)
    result = diagnose(case, load_kb(args.kb))
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
