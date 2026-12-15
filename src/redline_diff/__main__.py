"""Allow executing the package with ``python -m redline_diff``."""

from __future__ import annotations

from redline_diff.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
