"""Entry point: ``./run python -m vnoise.checks <name>... | all``."""

import sys

from vnoise.checks import main

sys.exit(main(sys.argv[1:]))
