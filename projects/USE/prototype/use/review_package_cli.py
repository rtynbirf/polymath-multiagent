"""Register a validated immutable ReviewPackage in the local USE review service DB.

This is an operator-side command, not an HTTP endpoint. Feed it a package
produced by ReviewPackageBuilder with an explicit authorized reviewer audience;
packages without the versioned audience policy are rejected before registration.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from .review_choice import ReviewPackageRegistry


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package_json", type=Path)
    args = parser.parse_args()
    database = os.environ.get("USE_REVIEW_DB", "").strip()
    if not database:
        parser.error("USE_REVIEW_DB is required")
    package = json.loads(args.package_json.read_text(encoding="utf-8"))
    registered = ReviewPackageRegistry(database).register_package(package)
    print(json.dumps(registered, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
