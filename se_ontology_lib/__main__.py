"""Command-line entry point: python -m se_ontology_lib verify"""
from __future__ import annotations

import argparse
import json
import sys

from .verify import verify


def main(argv=None):
    parser = argparse.ArgumentParser(description="Verify the SE ontology RDF/OWL, SKOS, and examples.")
    parser.add_argument("--root", default=".", help="Repository root directory (default: current directory).")
    parser.add_argument("--module", default=None, help="Validate examples for only this module prefix.")
    parser.add_argument("--skip-shacl", action="store_true", help="Skip SHACL validation of example instances.")
    parser.add_argument("--json", action="store_true", help="Print the report as JSON.")
    parser.add_argument("command", nargs="?", default="verify", choices=["verify"], help="Command to run.")
    args = parser.parse_args(argv)

    report = verify(args.root, module=args.module, run_shacl=not args.skip_shacl)
    if args.json:
        print(json.dumps(report, indent=2, default=str))
    else:
        print("SE Ontology integrity verification")
        print("================================")
        for name, ok in report["checks"].items():
            print(f"[{'PASS' if ok else 'FAIL'}] {name}")
        print("Stats:", json.dumps(report["stats"], indent=2, default=str))
        if report["warnings"]:
            print("\nWarnings:")
            for w in report["warnings"][:20]:
                print(" -", w)
        if report["errors"]:
            print(f"\nErrors ({len(report['errors'])}):")
            for e in report["errors"][:80]:
                print(" -", e)
            if len(report["errors"]) > 80:
                print(f" ... and {len(report['errors']) - 80} more")
        else:
            print("\nAll checks passed.")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
