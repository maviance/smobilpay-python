"""`python -m smoke_test [path] [--only NEEDLE ...]` — run the smoke-test harness.

Path resolution order (matches Java):
  1. First positional CLI argument
  2. $SMOBILPAY_SMOKE_CONFIG
  3. ./smoke-test.json

Examples:
  python -m smoke_test                              # run every scenario
  python -m smoke_test smoke-test.json              # explicit config path
  python -m smoke_test --only history               # run scenarios whose
                                                    #   name contains "history"
  python -m smoke_test --only history --only quote  # run several scenarios
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from smoke_test.config import SmokeTestConfig, resolve_config_path
from smoke_test.runner import SmokeRunner


def _parse_args(args: list[str]) -> tuple[list[str], list[str]]:
    """Split argv into (positional-args-for-resolve_config_path, --only filters)."""
    parser = argparse.ArgumentParser(
        prog="python -m smoke_test",
        description="Run the Smobilpay smoke-test harness.",
        add_help=True,
    )
    parser.add_argument(
        "config",
        nargs="?",
        default=None,
        help="Path to smoke-test config JSON (defaults: $SMOBILPAY_SMOKE_CONFIG"
        " then ./smoke-test.json).",
    )
    parser.add_argument(
        "--only",
        action="append",
        default=[],
        metavar="NEEDLE",
        help="Run only scenarios whose name contains NEEDLE (case-insensitive)."
        " Repeat to include several. Example: --only history",
    )
    ns = parser.parse_args(args)
    positional = [ns.config] if ns.config is not None else []
    return positional, list(ns.only)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    positional, only = _parse_args(args)
    path: Path = resolve_config_path(positional)
    if not path.is_file():
        sys.stderr.write(
            f"Configuration error: config file not found at {path.absolute()}."
            " Pass a path as the first argument, set SMOBILPAY_SMOKE_CONFIG,"
            " or create ./smoke-test.json (see smoke-test.example.json).\n"
        )
        return 2
    try:
        cfg = SmokeTestConfig.model_validate(json.loads(path.read_text()))
    except (json.JSONDecodeError, ValidationError) as exc:
        sys.stderr.write(f"Configuration error: could not parse {path.absolute()}: {exc}\n")
        return 2
    return SmokeRunner(cfg, only=only).run()


if __name__ == "__main__":
    sys.exit(main())
