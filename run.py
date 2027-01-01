"""Run John Crossword on this computer. No package install or network required."""

import sys

if sys.version_info < (3, 11):  # noqa: UP036 - this check runs before importing engine modules
    sys.exit("John Crossword needs Python 3.11 or newer. Check with python --version.")

if __name__ == "__main__":
    sys.dont_write_bytecode = True
    from engine.cli import main

    raise SystemExit(main())
