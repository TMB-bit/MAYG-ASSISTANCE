"""Verify the local Python runtime used by MAYG-ASSISTANCE.

This utility is safe to run during setup. It does not access SMS, contacts,
network services, credentials, or start the automatic reply engine.
"""
from __future__ import annotations

import sys


def main() -> int:
    print("MAYG-ASSISTANCE runtime check")
    print(f"Python: {sys.version.split()[0]}")
    print("Status: runtime is available")
    print("Automatic SMS replies: NOT started")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
