"""Entry point for the packaged build.

Only starts the application; all packaging decisions live in novelWrite.spec.
"""

import sys

from novelwriter import main

if __name__ == "__main__":
    main()
    sys.exit(0)
