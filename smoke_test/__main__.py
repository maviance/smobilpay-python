"""`python -m smoke_test [path]` — run the smoke-test harness.

Path resolution order (matches Java):
  1. First CLI argument
  2. $SMOBILPAY_SMOKE_CONFIG
  3. ./smoke-test.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from pydantic import ValidationError

from smoke_test.config import SmokeTestConfig, resolve_config_path
from smoke_test.runner import SmokeRunner


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    path: Path = resolve_config_path(args)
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
    return SmokeRunner(cfg).run()


if __name__ == "__main__":
    sys.exit(main())
