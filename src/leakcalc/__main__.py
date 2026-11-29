"""``python -m leakcalc`` runs the command line (see :mod:`leakcalc.cli`)."""

import sys

from .cli import main

sys.exit(main())
