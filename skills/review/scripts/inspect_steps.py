"""Read one UI test source from the selected suite and print the redacted delivery."""
import argparse
import json
import re
from pathlib import Path

from ui_test_core.suite import selected_suite


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--run-root", type=Path, help="directory containing relative V5 evidence references")
    parser.add_argument("--original", type=Path, help="original observations or V5 when reviewing an index")
    parser.add_argument("--anomalies", action="store_true", help="read pending exploration occurrences")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--reply", type=Path, help="record one unambiguous user reply from a UTF-8 JSON file")
    action.add_argument("--sync", action="store_true", help="refresh an already reviewed daily report")
    args = parser.parse_args()
    if (args.reply or args.sync) and not args.anomalies:
        parser.error("review actions require --anomalies")
    if args.anomalies and (args.original or args.run_root):
        parser.error("--anomalies takes a single exploration batch or report")
    try:
        capability = selected_suite().load_package("review")
        if args.anomalies:
            if args.reply:
                from ui_test_core.strict_json import load_strict_json
                result = capability.decide_anomalies(args.source, load_strict_json(args.reply))
            elif args.sync:
                result = capability.sync_anomalies(args.source)
            else:
                result = capability.review_anomalies(args.source)
        else:
            result = capability.review_file(args.source, run_root=args.run_root, original=args.original)
    except FileNotFoundError:
        parser.exit(2, "E_STEP_FILE_MISSING\n")
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
        if re.fullmatch(r"E_STEP_MATERIAL_REQUIRED: /cases/[0-9]+/steps", str(exc)):
            parser.exit(2, str(exc) + "\n")
        code = str(exc).split(":", 1)[0]
        parser.exit(2, (code if code.startswith("E_") and code.replace("_", "").isalnum() else "E_STEP_SOURCE_INVALID") + "\n")
    print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
