"""Write the release version into backend/pyproject.toml, backend/uv.lock and web/package.json.

Called by semantic-release's exec plugin. Registry publishing stays disabled while the repo
is private, so the version is only recorded, never uploaded.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main(version: str) -> None:
    if not re.fullmatch(r"\d+\.\d+\.\d+(-[0-9A-Za-z.-]+)?", version):
        raise SystemExit(f"not a semantic version: {version}")
    pyproject = ROOT / "backend" / "pyproject.toml"
    text = pyproject.read_text()
    pyproject.write_text(re.sub(r'(?m)^version = ".*"$', f'version = "{version}"', text, count=1))
    lock = ROOT / "backend" / "uv.lock"
    pattern = r'(?m)^(name = "rag-pr-gate"\nversion = )".*"$'
    lock.write_text(re.sub(pattern, rf'\1"{version}"', lock.read_text(), count=1))
    package = ROOT / "web" / "package.json"
    data = json.loads(package.read_text())
    data["version"] = version
    package.write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
