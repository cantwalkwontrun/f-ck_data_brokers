"""Start FDB Desktop from this checkout."""

import sys
from pathlib import Path

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'src'))

if __name__ == '__main__':
    from desktop.app import main

    main()
