# Driftbox.pyw
import sys

from driftbox.__main__ import main

if __name__ == "__main__":
    main(["--gui", *sys.argv[1:]])