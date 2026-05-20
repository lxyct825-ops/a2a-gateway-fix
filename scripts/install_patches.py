#!/usr/bin/env python3
"""
A2A Gateway Fix — Install Patches Script
Usage: python install_patches.py /path/to/a2a-gateway/
"""

import sys
import os
import subprocess
from pathlib import Path

PATCHES_DIR = Path(__file__).parent / "patches"
PATCHES = sorted(PATCHES_DIR.glob("*.patch"))

def main():
    if len(sys.argv) < 2:
        print("Usage: python install_patches.py /path/to/a2a-gateway/")
        sys.exit(1)

    target = Path(sys.argv[1]).resolve()
    if not target.exists():
        print(f"Error: {target} does not exist")
        sys.exit(1)

    for patch in PATCHES:
        print(f"Applying {patch.name}...")
        result = subprocess.run(
            ["git", "apply", str(patch)],
            cwd=str(target),
            capture_output=True, text=True,
        )
        if result.returncode == 0:
            print(f"  ✅ {patch.name}")
        else:
            print(f"  ❌ {patch.name}: {result.stderr.strip()}")

    print("\nDone! Restart Gateway to apply changes.")

if __name__ == "__main__":
    main()
