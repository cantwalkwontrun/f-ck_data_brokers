"""Open the desktop preview directly from a packaged demo shortcut."""

import sys

from desktop.app import main

if __name__ == '__main__':
    sys.argv.append('--demo')
    main()
