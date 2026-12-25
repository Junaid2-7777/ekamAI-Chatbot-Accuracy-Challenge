"""Build the positive deployment manifest directly from committed Git objects."""

import argparse
import base64
import json
import re
import subprocess
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENTRYPOINTS = {"main.py", "uv.lock", "pyproject.toml", ".python-version"}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def manifest(revision="HEAD", *, content=False):
    commit = git("rev-parse", "--verify", f"{revision}^{{commit}}").decode().strip()
    files = []
    for name in git("ls-tree", "--name-only", "-r", commit).decode().splitlines():
        if name not in ENTRYPOINTS and not re.fullmatch(r"support/[a-z_]+\.py", name):
            continue
        if name in ("support/adaption.py", "support/__main__.py"):
            continue
        data = git("show", commit + ":" + name)
        if re.search(
            rb"(?i)(?:postgres(?:ql)?://[^/\s]+:[^/\s]+@|adaption_api_key\s*=|-----BEGIN [A-Z ]+PRIVATE KEY)",
            data,
        ):
            raise ValueError("Forbidden material in runtime file " + name)
        item = dict(file=name, size=len(data), sha256=sha256(data).hexdigest())
        if content:
            item["data"] = base64.b64encode(data).decode()
        files.append(item)
    included = {f["file"] for f in files}
    if not ENTRYPOINTS | {"support/api.py", "support/continuity.py", "support/service.py"} <= included:
        raise ValueError("Incomplete runtime")
    digest = sha256("".join(f["file"] + ":" + f["sha256"] + "\n" for f in files).encode()).hexdigest()
    return dict(commit=commit, digest=digest, files=files)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--revision", default="HEAD")
    p.add_argument("--export", type=Path, help="Export into a new empty deployment directory")
    p.add_argument(
        "--encoded", action="store_true", help="Include file content for the deployment client"
    )
    args = p.parse_args()
    m = manifest(args.revision, content=args.encoded or args.export is not None)
    if args.export:
        args.export.mkdir(parents=True, exist_ok=False)
        for item in m["files"]:
            path = args.export / item["file"]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(base64.b64decode(item.pop("data")))
    print(json.dumps(m, separators=(",", ":")))


if __name__ == "__main__":
    main()
