# Driftbox.pyw — double-click launcher (Windows). Opens the control panel, no console.
import sys

from driftbox.__main__ import main

if __name__ == "__main__":
    main(["--gui", *sys.argv[1:]])