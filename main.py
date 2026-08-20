#!/usr/bin/env python3
"""CLI entry point for the isolated discrete verification POC."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _ensure_import_path() -> None:
    root = Path(__file__).resolve().parent
    root_str = str(root)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Run the discrete Python verification pipeline "
            "(syntax, loop depth, hazards, branching, bounds) and emit repair guidance."
        )
    )
    parser.add_argument(
        "source",
        nargs="?",
        help="Path to a Python source file. Omit to read stdin or use --demo.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run built-in failing and passing demos.",
    )
    parser.add_argument(
        "--attempt",
        type=int,
        default=0,
        help="Attempt index for retry accounting (default: 0).",
    )
    parser.add_argument(
        "--max-retries",
        type=int,
        default=3,
        help="Retry budget passed to RepairStrategyAgent (default: 3).",
    )
    parser.add_argument(
        "--strict-bounds",
        action="store_true",
        help="Treat bounds warnings as policy violations.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON.",
    )
    return parser


def _print_human(result) -> None:
    validation = result.validation
    print(f"compliant: {bool(validation and validation.is_compliant)}")
    if result.ir_summary:
        print(
            "ir: "
            f"functions={result.ir_summary.get('function_count', 0)} "
            f"loops={result.ir_summary.get('loop_count', 0)} "
            f"branches={result.ir_summary.get('branch_count', 0)} "
            f"max_loop_depth={result.ir_summary.get('max_loop_depth', 0)}"
        )
    print(f"findings: {len(result.findings)}")
    for finding in result.findings:
        print(f"  [{finding.severity}] {finding.engine}: {finding.summary}")
    if validation and validation.violations:
        print(f"violations: {len(validation.violations)}")
        for violation in validation.violations:
            print(
                f"  - {violation.kind}: {violation.summary} "
                f"(current={violation.current_value}, allowed={violation.allowed_value})"
            )
    if validation and validation.advisories:
        print(f"advisories: {len(validation.advisories)}")
        for advisory in validation.advisories:
            print(f"  - {advisory.kind}: {advisory.summary}")
    if result.repair:
        print(f"repair.mode: {result.repair.mode}")
        print(f"repair.rationale: {result.repair.rationale}")
        for instruction in result.repair.repair_instructions:
            print(f"  {instruction}")


def _run_one(source: str, args: argparse.Namespace):
    from pipeline import run_discrete_pipeline

    policy = {}
    if args.strict_bounds:
        policy["allow_bounds_warnings"] = False
    return run_discrete_pipeline(
        source,
        policy=policy or None,
        attempt_index=args.attempt,
        max_retries=args.max_retries,
    )


def _demo_sources() -> list[tuple[str, str]]:
    failing = '''\
CACHE = []

def messy(items):
    global CACHE
    total = 0
    for a in items:
        for b in a:
            for c in b:
                if c > 0:
                    if c % 2 == 0:
                        if c % 3 == 0:
                            if c % 5 == 0:
                                if c % 7 == 0:
                                    CACHE.append(c)
                                    total += c
    return total
'''
    passing = '''\
def score(values):
    """Sum positive even values with shallow control flow."""
    total = 0
    for value in values:
        if value > 0 and value % 2 == 0:
            total += value
    return total
'''
    return [("failing_demo.py", failing), ("passing_demo.py", passing)]


def main(argv: list[str] | None = None) -> int:
    _ensure_import_path()
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.demo:
        exit_code = 0
        for label, source in _demo_sources():
            print(f"=== {label} ===")
            result = _run_one(source, args)
            if args.json:
                print(json.dumps(result.to_dict(), indent=2))
            else:
                _print_human(result)
            print()
            if result.validation and not result.validation.is_compliant:
                exit_code = 1
        return exit_code

    if args.source:
        source = Path(args.source).read_text(encoding="utf-8")
    elif not sys.stdin.isatty():
        source = sys.stdin.read()
    else:
        parser.error("provide a source file path, pipe source on stdin, or pass --demo")

    result = _run_one(source, args)
    if args.json:
        print(json.dumps(result.to_dict(), indent=2))
    else:
        _print_human(result)
    return 0 if result.validation and result.validation.is_compliant else 1


if __name__ == "__main__":
    raise SystemExit(main())
