"""Uncompressed size of a local Docker image, and an optional size budget.

The size is the sum of the image's layer sizes from `docker history`, which counts every
layer once, uncompressed, and gives the same number whether the daemon uses the classic
image store or the containerd store (`docker image inspect .Size` does not: the containerd
store adds the compressed blobs on top).

  python scripts/image_size.py rag-pr-gate-api:local
  python scripts/image_size.py rag-pr-gate-api:ci --max-mb 600
"""

from __future__ import annotations

import argparse
import subprocess
import sys


def layer_bytes(history: str) -> int:
    """Sum the byte counts that `docker history -H=false --format {{.Size}}` prints."""
    return sum(int(line) for line in history.split() if line.strip())


def image_bytes(tag: str) -> int:
    out = subprocess.run(
        ["docker", "history", "-H=false", "--format", "{{.Size}}", tag],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return layer_bytes(out)


def human(size: int) -> str:
    return f"{size / 1e9:.2f} GB" if size >= 1e9 else f"{size / 1e6:.0f} MB"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("tag")
    parser.add_argument("--max-mb", type=float, help="fail when the image is larger than this")
    args = parser.parse_args()
    size = image_bytes(args.tag)
    print(f"{args.tag}: {human(size)} ({size} bytes, uncompressed)")
    if args.max_mb is not None and size > args.max_mb * 1e6:
        print(f"over the {args.max_mb:g} MB budget")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
