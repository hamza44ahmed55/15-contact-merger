#!/usr/bin/env python3
"""Merge two contact exports and drop the duplicates.

    python3 merge_contacts.py old.csv new.csv -o merged.csv
    python3 merge_contacts.py old.csv new.csv -o merged.csv --decisions decisions.json
"""

import sys

from contactmerge.cli import main

if __name__ == "__main__":
    sys.exit(main())
